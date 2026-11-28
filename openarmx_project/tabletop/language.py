"""Imitate Cartesian stage targets from controlled-language tokens and an overhead RGB centroid."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from .run import episode, script

COMMANDS = {
    "拉开抽屉并把方块收好": "drawer",
    "左手把物块递给右手": "handoff",
    "双手把毛巾对折一次": "fold",
}
ORDER = list(COMMANDS.values())
MAX_STAGES = 16


def features(word, stage, x):
    indicator = np.zeros((3, MAX_STAGES))
    if word is None:
        indicator[:, stage] = 1 / 3
    else:
        indicator[ORDER.index(COMMANDS[word]), stage] = 1
    return np.r_[indicator.ravel(), indicator.ravel() * (x - 0.22) * 100]


def examples(seeds):
    inputs = []
    outputs = []
    for seed in seeds:
        x = 0.22 + np.random.default_rng(seed).uniform(-0.013, 0.013)
        for word, task in COMMANDS.items():
            _, stages = script(task, x)
            for i in range(MAX_STAGES):
                _, l, r = stages[min(i, len(stages) - 1)]
                inputs.append(features(word, i, x))
                outputs.append(np.r_[l, r, float(i >= len(stages) - 1)])
    return np.array(inputs), np.array(outputs)


def train(path, seeds=range(40,72)):
    x,y=examples(seeds)
    weights = np.linalg.solve(x.T @ x + 1e-8 * np.eye(x.shape[1]), x.T @ y)
    np.savez(path, weights=weights)


def plan(weights, word, x):
    trajectory = []
    for i in range(MAX_STAGES):
        y = features(word, i, x) @ weights
        trajectory.append(y[:8].reshape(2, 4))
        if y[-1] > 0.5:
            break
    return trajectory


def trial(args):
    task, word, seed, weights = args
    row = episode(task, seed, camera=True, planner=lambda x: plan(weights, word, x))
    return dict(instruction=word or "遮蔽指令", **row)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--instruction", choices=COMMANDS)
    p.add_argument("--seed", type=int, default=910)
    p.add_argument("--out", type=Path, default=Path("results/tabletop"))
    args = p.parse_args()
    model = args.out / "cartesian_bc.npz"
    if args.instruction:
        w = np.load(model)["weights"]
        print(trial((COMMANDS[args.instruction], args.instruction, args.seed, w)))
        return
    train(model)
    w = np.load(model)["weights"]
    tests = [
        (task, cmd, seed, w)
        for word, task in COMMANDS.items()
        for cmd in (word, None)
        for seed in range(910, 918)
    ]
    with ProcessPoolExecutor(8) as pool, (args.out / "language.csv").open("w") as f:
        writer = None
        for row in pool.map(trial, tests):
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            f.flush()


if __name__ == "__main__":
    main()
