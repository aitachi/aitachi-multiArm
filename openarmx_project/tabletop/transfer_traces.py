"""Export phase-end measured payload positions for independent component tests."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .training_audit import fresh, write_csv


def replay(seed):
    import numpy as np
    weights = Path("results/audit_v2/tabletop")
    rows = []
    for condition in ("nominal", "bias20"):
        result, trace = fresh((weights, "handoff", condition, seed, "ppo", 17))
        target_x = 0.22 + np.random.default_rng(seed).uniform(-0.013, 0.013)
        for sample in trace["stage_trace"]:
            x, y, z = sample["object_xyz_m"]
            rows.append(dict(seed=seed, condition=condition, stage=sample["stage"],
                             x=x, y=y, z=z, target_x=target_x, target_y=-0.14,
                             local_success=result["success"]))
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        rows = [row for trace in pool.map(replay, range(11000, 11100)) for row in trace]
    write_csv(Path("results/heldout/handoff-stages.csv"), rows)
