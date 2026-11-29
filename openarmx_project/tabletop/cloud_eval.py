"""Run fresh paired rollouts in restartable single-seed shards."""
import argparse
import csv
import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from .training_audit import TASKS, fresh

ROOT = Path("results/cloud30k")
METHODS = ("firm", "ppo", "pca_token", "routed_token", "masked")


def evaluate_seed(seed):
    target = ROOT / "shards" / f"{seed}.csv"
    if target.exists():
        with target.open() as stream:
            old = list(csv.DictReader(stream))
        keys = {(r["task"], r["condition"], r["method"]) for r in old if int(r["seed"]) == seed}
        if len(old) == len(keys) == 30:
            return seed
        raise ValueError(f"Incomplete shard: {target}")
    temp = target.with_suffix(f".{os.getpid()}.tmp")
    with temp.open("w", newline="") as stream:
        writer = None
        for task in TASKS:
            for condition in ("nominal", "bias20"):
                for method in METHODS:
                    row, _ = fresh((ROOT / "refit", task, condition, seed, method, 17))
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
    temp.replace(target)
    return seed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    (ROOT / "shards").mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        for seed in pool.map(evaluate_seed, range(30000, 31000)):
            print(f"seed={seed} complete", flush=True)
