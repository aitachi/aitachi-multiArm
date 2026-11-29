"""Paired, fresh physics rollouts from the archived RGB planner and grasp heads."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from .training_audit import TASKS, fresh, write_csv


def evaluate(case):
    row, _ = fresh(case)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    weights = Path("results/audit_v2/tabletop")
    cases = [(weights, task, condition, placement, method, 17)
             for placement in range(11000, 11100)
             for task in TASKS
             for condition in ("nominal", "bias20")
             for method in ("firm", "ppo", "masked", "pca_token", "routed_token")]
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        rows = list(pool.map(evaluate, cases, chunksize=2))
    assert len(rows) == 3000
    output = Path("results/heldout")
    output.mkdir(exist_ok=True, parents=True)
    write_csv(output / "episodes.csv", rows)


if __name__ == "__main__":
    main()
