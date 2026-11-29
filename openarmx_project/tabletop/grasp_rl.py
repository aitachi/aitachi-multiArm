"""Two-decision contact-conditioned PPO with exact finite branching of genuine MuJoCo rollouts."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from .calibration import TASKS
from .run import episode

GAPS = (0.001, 0.007, 0.014)
TRAIN = range(140, 146)
TEST = range(940, 948)


def measure(key):
    task, seed, a, b = key
    feedback = []

    def act(phase, force):
        feedback.append(force.tolist())
        return GAPS[(a, b)[phase]]

    row = episode(task, seed, grasp_policy=act)
    row.pop("worst_pair", None)
    row.pop("worst_stage", None)
    assert len(feedback) == 2
    return dict(first=a, second=b, left_N=feedback[1][0], right_N=feedback[1][1], **row)


def feature(task, phase, first, forces):
    # Task instruction, contact option boundary, previous grip choice and two measured forces.
    return np.r_[
        1.0,
        np.eye(3)[task],
        phase,
        np.eye(3)[first] if phase else np.zeros(3),
        np.log1p(forces) / 4,
    ]


def prob(x):
    e = np.exp(x - x.max())
    return e / e.sum()


class Policy:
    def __init__(self, method, seed, encoder):
        self.method = method
        self.rng = np.random.default_rng(seed)
        self.center, self.axes = encoder
        self.width = 10 if method == "ppo" else 6
        self.actor = np.zeros((2 if method == "routed_token" else 1, self.width, 3))
        self.critic = np.zeros(self.actor.shape[:2])

    def encode(self, x, phase):
        z = x if self.method == "ppo" else np.r_[1.0, (x - self.center) @ self.axes]
        return z, phase if self.method == "routed_token" else 0

    def take(self, x, phase, train):
        z, route = self.encode(x, phase)
        p = prob(z @ self.actor[route])
        a = int(self.rng.choice(3, p=p) if train else p.argmax())
        return a, (z, route, a, p[a], z @ self.critic[route])

    def update(self, batch, log=None):
        adv = np.array([ret - record[-1] for record, ret in batch])
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        if log is not None:
            prior=np.array([prob(z@self.actor[k]) for (z,k,*_),ret in batch])
        for iteration in range(4):
            actor = np.zeros_like(self.actor)
            critic = np.zeros_like(self.critic)
            for ((z, k, a, old, _), ret), v in zip(batch, adv):
                p = prob(z @ self.actor[k])
                ratio = p[a] / old
                if (v >= 0 and ratio < 1.2) or (v < 0 and ratio > 0.8):
                    actor[k] += np.outer(z, np.eye(3)[a] - p) * ratio * v
                critic[k] += z * (ret - z @ self.critic[k])
            self.actor += 0.32 * actor / len(batch)
            self.critic += 0.13 * critic / len(batch)
            if log is not None:
                after=np.array([prob(z@self.actor[k]) for (z,k,*_),ret in batch])
                actions=[r[2] for r,ret in batch]
                ratios=after[np.arange(len(batch)),actions]/prior[np.arange(len(batch)),actions]
                targets=np.array([ret for r,ret in batch])
                values=np.array([z@self.critic[k] for (z,k,*_),ret in batch])
                log(dict(inner=iteration+1,actor_loss=float(-np.minimum(ratios*adv,np.clip(ratios,.8,1.2)*adv).mean()),
                         critic_mse=float(np.mean((targets-values)**2)),entropy=float(-np.mean(np.sum(after*np.log(after),axis=1))),
                         exact_kl=float(np.sum(prior*np.log(prior/after),axis=1).mean()),
                         clip_fraction=float(np.mean(abs(ratios-1)>.2)),ratio_min=float(ratios.min()),ratio_max=float(ratios.max()),
                         actor_grad_norm=float(np.linalg.norm(actor)/len(batch)),critic_grad_norm=float(np.linalg.norm(critic)/len(batch))))



def fit(data, method, seed, encoder, observer=None, policy=None):
    pi = policy if policy is not None else Policy(method, seed, encoder)
    history = []
    for epoch in range(38):
        samples = []
        batch = []
        rewards = []
        for _ in range(48):
            t = int(pi.rng.integers(3))
            s = int(pi.rng.choice(TRAIN))
            a, first = pi.take(feature(t, 0, 0, [0, 0]), 0, True)
            prefix = data[t, s, a, 0]
            b, second = pi.take(
                feature(t, 1, a, [prefix["left_N"], prefix["right_N"]]), 1, True
            )
            terminal = data[t, s, a, b]
            reward = terminal["success"] - 0.012 * terminal["peak_contact_depth_mm"]
            batch.extend(((first, reward), (second, reward)))
            rewards.append(reward)
            if observer is not None:
                samples.append(dict(task=TASKS[t],placement=s,first=a,second=b,first_prob=first[3],second_prob=second[3],
                                    first_route=first[1],second_route=second[1],left_N=prefix["left_N"],right_N=prefix["right_N"],
                                    success=terminal["success"],depth_mm=terminal["peak_contact_depth_mm"],reward=reward))
        if observer is None:
            pi.update(batch)
        else:
            updates=[]
            pi.update(batch,updates.append)
            observer(epoch+1,samples,updates,pi)
        history.append(np.mean(rewards))
    return pi, history


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--out", type=Path, default=Path("results/tabletop/grasp_rl"))
    args = p.parse_args()
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    cache = out / "physics.csv"
    keys = [
        (t, s, a, b)
        for t in TASKS
        for s in (*TRAIN, *TEST)
        for a in range(3)
        for b in range(3)
    ]
    existing = set()
    if args.resume and cache.exists():
        with cache.open() as f:
            for r in csv.DictReader(f):
                existing.add(
                    (r["task"], int(r["seed"]), int(r["first"]), int(r["second"]))
                )
    with (
        cache.open("a" if existing else "w") as f,
        ProcessPoolExecutor(args.workers) as pool,
    ):
        writer = None
        for row in pool.map(measure, [k for k in keys if k not in existing]):
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=row)
                if not existing:
                    writer.writeheader()
            writer.writerow(row)
            f.flush()
    data = {}
    with cache.open() as f:
        for row in csv.DictReader(f):
            key = (
                TASKS.index(row["task"]),
                int(row["seed"]),
                int(row["first"]),
                int(row["second"]),
            )
            assert key not in data
            data[key] = {
                k: float(row[k])
                for k in ("left_N", "right_N", "success", "peak_contact_depth_mm")
            }
    assert len(data) == len(keys)
    observations = []
    for (t, s, a, b), row in data.items():
        prefix = data[t, s, a, 0]
        assert all(abs(prefix[k] - row[k]) < 1e-6 for k in ("left_N", "right_N"))
        if s in TRAIN and b == 0:
            observations.extend(
                [
                    feature(t, 0, 0, [0, 0]),
                    feature(t, 1, a, [row["left_N"], row["right_N"]]),
                ]
            )
    x = np.array(observations)
    center = x.mean(0)
    axes = np.linalg.svd(x - center, full_matrices=False)[2][:5].T
    results = []
    for method in (
        "fixed_firm",
        "fixed_mid",
        "fixed_loose",
        "ppo",
        "pca_token",
        "routed_token",
    ):
        for seed in (0,) if method.startswith("fixed") else (17, 29, 43):
            if not method.startswith("fixed"):
                pi, history = fit(data, method, seed, (center, axes))
                np.savez(
                    out / f"{method}-{seed}.npz",
                    actor=pi.actor,
                    critic=pi.critic,
                    center=center,
                    axes=axes,
                    train_reward=history,
                )
            for t, task in enumerate(TASKS):
                for s in TEST:
                    if method.startswith("fixed"):
                        a = b = ("fixed_firm", "fixed_mid", "fixed_loose").index(method)
                    else:
                        a, _ = pi.take(feature(t, 0, 0, [0, 0]), 0, False)
                        row = data[t, s, a, 0]
                        b, _ = pi.take(
                            feature(t, 1, a, [row["left_N"], row["right_N"]]), 1, False
                        )
                    results.append(
                        dict(
                            method=method,
                            train_seed=seed,
                            task=task,
                            seed=s,
                            first=a,
                            second=b,
                            **data[t, s, a, b],
                        )
                    )
    with (out / "scores.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=results[0])
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
