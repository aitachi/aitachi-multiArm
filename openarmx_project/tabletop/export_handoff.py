"""Record 125 Hz joint targets from fresh RGB VLA + deterministic PPO episodes."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import language
from .grasp_rl import GAPS, Policy, TASKS, feature
from .run import episode


def export(seed):
    root = Path("results/audit_v2/tabletop")
    with np.load(root / "vla-32.npz") as data:
        weights = data["weights"]
    with np.load(root / "ppo-17.npz") as data:
        policy = Policy("ppo", 17, (data["center"], data["axes"]))
        policy.actor = data["actor"]
    commands = []
    choices = []
    def grip(phase, forces):
        state = feature(TASKS.index("handoff"), phase, choices[0] if phase else 0, forces)
        action, _ = policy.take(state, phase, False)
        choices.append(action)
        return GAPS[action]
    def record(model, data, target):
        commands.append(target.copy())
        return target
    episode("handoff", seed, camera=True, planner=lambda x: language.plan(weights, "左手把物块递给右手", x),
            grasp_policy=grip, transport=record)
    return np.array(commands, dtype=np.float32)


if __name__ == "__main__":
    seeds = np.arange(11000, 11032)
    with ProcessPoolExecutor(3) as pool:
        actions = np.stack(list(pool.map(export, seeds)))
    np.savez_compressed("results/heldout/handoff-controls.npz", commands=actions, seeds=seeds)
