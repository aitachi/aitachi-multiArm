"""One-decision categorical PPO on measured full-episode returns (finite simulator outcome cache)."""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from .run import episode

TASKS = ("drawer", "handoff", "fold")
# Injected x-registration errors for three fixture/camera setups, in metres.
BIAS = (0.024, -0.024, 0.024)
ACTIONS = np.array([-0.024, 0.0, 0.024])
TRAIN = tuple(range(110, 116))
TEST = tuple(range(910, 918))


def measure(key):
    t, s, a, condition = key
    bias = BIAS[t] if condition == "shifted" else 0.0
    row = episode(TASKS[t], s, offset_adjust=bias + ACTIONS[a], camera=True)
    row.pop("worst_pair", None)
    row.pop("worst_stage", None)
    return dict(
        context=t,
        action=a,
        condition=condition,
        split="train" if s in TRAIN else "test",
        **row,
    )


def learn(data, seed, blind):
    rng = np.random.default_rng(seed)
    logits = np.zeros((1 if blind else 3, 3))
    history = []
    for epoch in range(45):
        old = np.exp(logits - logits.max(axis=1, keepdims=True))
        old /= old.sum(axis=1, keepdims=True)
        ctx = rng.integers(3, size=48)
        states = ctx * 0 if blind else ctx
        choices = [rng.choice(3, p=old[state]) for state in states]
        rewards = np.array(
            [
                data[t, int(rng.choice(TRAIN)), a, "shifted"]["success"]
                for t, a in zip(ctx, choices)
            ]
        )
        adv = rewards.astype(float)
        for state in np.unique(states):
            mask = states == state
            adv[mask] -= rewards[mask].mean()
        for _ in range(5):
            probs = np.exp(logits - logits.max(axis=1, keepdims=True))
            probs /= probs.sum(axis=1, keepdims=True)
            ratio = probs[states, choices] / old[states, choices]
            active = np.where(adv > 0, ratio < 1.2, ratio > 0.8)
            gradients = (ratio * adv * active)[:, None] * (
                np.eye(3)[choices] - probs[states]
            )
            np.add.at(logits, states, 0.65 * gradients / len(ctx))
        history.append(float(rewards.mean()))
    return logits, history


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--out", type=Path, default=Path("results/tabletop/calibration"))
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    keys = [
        (t, s, a, c)
        for t in range(3)
        for s in TRAIN + TEST
        for a in range(3)
        for c in (("shifted",) if s in TRAIN else ("shifted", "clean"))
    ]
    data = {}
    cache = out / "physics.csv"
    if args.resume and cache.exists():
        with cache.open() as f:
            for row in csv.DictReader(f):
                for field in ("context", "seed", "action", "success"):
                    row[field] = int(row[field])
                data[row["context"], row["seed"], row["action"], row["condition"]] = row
    remaining = [key for key in keys if key not in data]
    with (
        ProcessPoolExecutor(args.workers) as pool,
        cache.open("a" if data else "w") as file,
    ):
        writer = None
        for row in pool.map(measure, remaining):
            if writer is None:
                writer = csv.DictWriter(file, fieldnames=list(row))
                if not data:
                    writer.writeheader()
            writer.writerow(row)
            file.flush()
            data[row["context"], row["seed"], row["action"], row["condition"]] = row
    assert set(data) == set(keys)
    results = []

    def assess(method, seed, actions):
        for condition in ("shifted", "clean"):
            for t, act in enumerate(actions):
                for s in TEST:
                    row = data[t, s, int(act), condition]
                    results.append(
                        dict(
                            method=method,
                            train_seed=seed,
                            task=TASKS[t],
                            test_seed=s,
                            condition=condition,
                            correction_mm=round(ACTIONS[act] * 1000),
                            success=row["success"],
                        )
                    )

    assess("uncorrected", 0, [1] * 3)
    best = [
        np.argmax(
            [sum(data[t, s, a, "shifted"]["success"] for s in TRAIN) for a in range(3)]
        )
        for t in range(3)
    ]
    assess("grid_calibration", 0, best)
    for blind in (False, True):
        for seed in (17, 29, 43):
            name = "blind_ppo" if blind else "task_ppo"
            weights, history = learn(data, seed, blind)
            (out / f"{name}-{seed}.json").write_text(
                json.dumps(dict(logits=weights.tolist(), training_return=history))
            )
            actions = weights.argmax(axis=1)
            assess(name, seed, np.repeat(actions, 3) if blind else actions)
    with (out / "scores.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
