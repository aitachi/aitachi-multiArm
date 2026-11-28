"""Matched solver sensitivity check with pair-level penetration diagnostics."""

from concurrent.futures import ProcessPoolExecutor
import csv
from .run import episode


def measure(case):
    task, s, profile = case
    return dict(profile=profile, **episode(task, s, contact_profile=profile))


if __name__ == "__main__":
    cases = [
        (t, s, p)
        for t in ("drawer", "handoff", "fold")
        for s in range(8)
        for p in (
            ("standard", "stiff", "raised_tabs")
            if t == "fold"
            else ("standard", "stiff")
        )
    ]
    with (
        ProcessPoolExecutor(2) as pool,
        open("results/tabletop/compliance.csv", "w") as f,
    ):
        w = None
        for r in pool.map(measure, cases):
            if w is None:
                w = csv.DictWriter(f, fieldnames=r)
                w.writeheader()
            w.writerow(r)
            f.flush()
