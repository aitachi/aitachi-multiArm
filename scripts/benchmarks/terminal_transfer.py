"""Component tests using measured PPO/VLA trajectories and upstream task predicates.

The handover test releases the RoboTwin-sized block in SAPIEN. The lift test
evaluates RoboDojo's height predicate on the source trajectory, at the last
held sample and at task completion. Neither is an official benchmark rollout.
"""
import argparse
import csv
import itertools
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import sapien

from upstream import TWIN, DOJO, predicate


def brick(scene, half_size, position, dynamic):
    builder = scene.create_actor_builder()
    builder.add_box_collision(half_size=half_size)
    builder.initial_pose = sapien.Pose(position)
    return builder.build() if dynamic else builder.build_static()


def handover(check, dx, dy):
    # Express coordinates relative to the table. Use the source trial's actual
    # horizontal release error; deliberately standardize orientation and speed.
    scene = sapien.Scene([sapien.physx.PhysxCpuSystem()])
    scene.set_timestep(0.002)
    brick(scene, [.5, .5, .025], [0, 0, -.025], False)
    plate = brick(scene, [.05, .05, .005], [0, 0, .005], False)
    block = brick(scene, [.03, .03, .10], [dx, dy, .12], True)
    block.find_component_by_type(sapien.physx.PhysxRigidDynamicComponent).mass = .01
    for _ in range(500):
        scene.step()
    # Upstream functional point 0 is bottom center and point 1 is top center.
    bottom = (block.pose * sapien.Pose([0, 0, -.1])).p
    top = (plate.pose * sapien.Pose([0, 0, .005])).p
    proxy = SimpleNamespace(box=SimpleNamespace(get_functional_point=lambda *_: sapien.Pose(bottom)),
                            target_box=SimpleNamespace(get_functional_point=lambda *_: sapien.Pose(top)),
                            is_right_gripper_open=lambda: True)
    return int(check(proxy)), *map(float, bottom - top)


def lift(check, start_z, z):
    layout = SimpleNamespace(get_instance_name=lambda **_: "payload",
                             get_instance_pose=lambda **_: ([0, 0, z], None))
    state = SimpleNamespace(layout_manager=layout, pre_state=[{"payload": {"pose": [0, 0, start_z]}}])
    return int(check(state, dict(env_idx=0, label="target", z_threshold=.1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("twin", type=Path)
    parser.add_argument("dojo", type=Path)
    args = parser.parse_args()
    success = predicate(args.twin, TWIN, "envs/handover_block.py", "handover_block", "check_success")
    height = predicate(args.dojo, DOJO, "env/reward_manager/func_parser.py", "Func_Parser", "is_lift")
    root = Path("results/heldout")
    with (root/"handoff-stages.csv").open() as source, (root/"transfer-components.csv").open("w") as output:
        writer = csv.writer(output)
        writer.writerow(["seed", "condition", "local_handover", "release_dx_m", "release_dy_m",
                         "settled_dx_m", "settled_dy_m", "settled_dz_m", "twin_release_pass",
                         "peak_stage_dz_m", "dojo_at_lift", "dojo_after_retreat"])
        for key, group in itertools.groupby(csv.DictReader(source), lambda row: (row["seed"], row["condition"])):
            stages = {r["stage"]: r for r in group}
            release = stages["release"]
            dx = float(release["x"]) - float(release["target_x"])
            dy = float(release["y"]) - float(release["target_y"])
            passed, *errors = handover(success, dx, dy)
            z = {stage: float(row["z"]) for stage, row in stages.items()}
            initial = z["settle"]
            writer.writerow([*key, release["local_success"], dx, dy, *errors, passed, max(z.values())-initial,
                             lift(height, initial, z["lift"]), lift(height, initial, z["retreat"])])


if __name__ == "__main__":
    main()
