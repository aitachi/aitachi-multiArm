"""Check paired coverage, split independence and checkpoint-driven execution in fresh MuJoCo data."""

import csv
import json
import subprocess
from pathlib import Path
import numpy as np
from .run import episode
from .grasp_rl import TASKS, GAPS, Policy, feature, TRAIN, TEST


def records(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))


def main():
    out = Path("results/tabletop")
    assert set(TRAIN).isdisjoint(TEST)
    checks = {}
    for filename, n, fields in (
        ("episodes.csv", 72, ("task", "seed", "disabled")),
        ("refined/episodes.csv", 27, ("task", "seed", "disabled")),
        ("language.csv", 48, ("task", "seed", "instruction")),
        ("compliance.csv", 56, ("task", "seed", "profile")),
        ("grasp_rl/physics.csv", 378, ("task", "seed", "first", "second")),
        ("grasp_rl/scores.csv", 288, ("task", "seed", "train_seed", "method")),
        ("calibration/physics.csv", 198, ("task", "seed", "action", "condition")),
        (
            "calibration/scores.csv",
            384,
            ("task", "test_seed", "train_seed", "method", "condition"),
        ),
    ):
        rows = records(out / filename)
        assert len(rows) == len({tuple(r[k] for k in fields) for r in rows}) == n, (
            filename
        )
        checks[filename] = n
    old = records(Path("results/bimanual/episodes.csv"))
    assert len(old) == 1824 and all(r["success"] in ("True", "False") for r in old)
    ros = [
        json.loads(s) for s in Path("logs/tabletop-ros.jsonl").read_text().splitlines()
    ]
    assert len(ros) == 3 and all(
        r["commands"] == r["feedback"] and r["joints"] == 18 and r["success"]
        for r in ros
    )
    replay = []
    for i, task in enumerate(TASKS):
        name = "routed_token"
        seed = 17
        with np.load(out / "grasp_rl" / f"{name}-{seed}.npz") as w:
            pi = Policy(name, seed, (w["center"], w["axes"]))
            pi.actor = w["actor"]
            pi.critic = w["critic"]
        actions = []

        def select(phase, forces):
            choice, _ = pi.take(
                feature(i, phase, actions[0] if phase else 0, forces), phase, False
            )
            actions.append(choice)
            return GAPS[choice]

        actual = episode(task, 940, grasp_policy=select)
        ref = next(
            r
            for r in records(out / "grasp_rl/scores.csv")
            if r["method"] == name
            and r["train_seed"] == "17"
            and r["seed"] == "940"
            and r["task"] == task
        )
        assert actions == [int(ref[k]) for k in ("first", "second")]
        assert (
            actual["success"] == float(ref["success"])
            and abs(
                actual["peak_contact_depth_mm"] - float(ref["peak_contact_depth_mm"])
            )
            < 0.02
        )
        replay.append(actual)
        video = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_streams",
                    "-of",
                    "json",
                    out / "refined" / (task + ".mp4"),
                ]
            )
        )["streams"][0]
        assert video["width"] == 1280 and int(video["nb_frames"]) >= 100
    print(
        json.dumps(
            dict(
                unique_rows=checks,

                ros_roundtrips=sum(r["feedback"] for r in ros),
                fresh_checkpoint_rollouts=replay,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
