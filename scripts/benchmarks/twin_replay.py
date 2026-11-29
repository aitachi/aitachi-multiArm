"""Open-loop negative control with the RoboTwin ALOHA URDF and handover geometry."""
import argparse
import csv
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import sapien
import transforms3d as t3d

from terminal_transfer import TWIN, brick, predicate


def robot(scene, root):
    assets = root / "assets/embodiments/aloha-agilex"
    loader = scene.create_urdf_loader()
    loader.fix_root_link = True
    urdf = assets/"urdf/arx5_description_isaac.urdf"
    srdf = ET.parse(assets/"srdf/arx5_description_isaac.srdf")
    links = {link.get("name") for link in ET.parse(urdf).findall("link")}
    # Some released SRDF exclusions refer to an absent link named "box".
    for exclusion in srdf.findall("disable_collisions"):
        if {exclusion.get("link1"), exclusion.get("link2")} - links:
            srdf.getroot().remove(exclusion)
    tree = ET.parse(urdf)
    for link in tree.findall("link"):
        for visual in link.findall("visual"):
            link.remove(visual)
    for mesh in tree.iter("mesh"):
        mesh.set("filename", str((urdf.parent / mesh.get("filename")).resolve()))
    with tempfile.NamedTemporaryFile(suffix=".urdf") as physical, tempfile.NamedTemporaryFile(suffix=".srdf") as cleaned:
        tree.write(physical, encoding="utf-8")
        physical.flush()
        srdf.write(cleaned, encoding="utf-8")
        cleaned.flush()
        builders, _, _ = loader.parse(physical.name, cleaned.name)
    builder = builders[0]
    for link in builder.link_builders:
        link.visual_records.clear()
    builder.initial_pose = sapien.Pose([0, -.65, 0], [.70710678, 0, 0, .70710678])
    articulation = builder.build()
    lookup = {j.name: j for j in articulation.active_joints}
    # Retarget joint order only. This measures naive embodiment transfer.
    joints = [lookup[f"{prefix}_joint{i}"] for prefix in ("fl","fr") for i in range(1,9)]
    for j in joints:
        j.set_drive_properties(1000, 200)
    return articulation, joints


def trial(root, seed, commands, check):
    scene = sapien.Scene([sapien.physx.PhysxCpuSystem()])
    scene.set_timestep(.004)
    brick(scene, [.65,.6,.025], [0,0,.715], False)
    rng = np.random.RandomState(seed)
    x, y = rng.uniform(-.25,-.05), rng.uniform(0,.25)
    rng.uniform(.842,.842)
    angles = rng.uniform([0,0,-.2], [0,0,.2])
    rotation = t3d.quaternions.qmult([.981,0,0,.195],t3d.euler.euler2quat(*angles))
    tx, ty = rng.uniform(.1,.25), rng.uniform(.15,.2)
    target = brick(scene, [.05,.05,.005], [tx,ty,.741], False)
    block = brick(scene, [.03,.03,.1], [x,y,.842], True)
    block.pose = sapien.Pose([x,y,.842], rotation)
    block.find_component_by_type(sapien.physx.PhysxRigidDynamicComponent).mass = .01
    arm,joints = robot(scene,root)
    low, high = np.array([j.get_limits()[0] for j in joints]).T
    initial = block.pose.p.copy()
    max_z = initial[2]
    for q in commands:
        # Each source arm has 7 hinges and two fingers. X5 has 6 hinges.
        wanted = np.r_[q[:6],q[7:9],q[9:15],q[16:18]].clip(low,high)
        for joint,v in zip(joints,wanted):
            joint.set_drive_target(float(v))
        scene.step()
        scene.step()
        max_z = max(max_z, block.pose.p[2])
    bottom = (block.pose * sapien.Pose([0,0,-.1])).p
    top = (target.pose * sapien.Pose([0,0,.005])).p
    values = {j.name:v for j,v in zip(arm.active_joints,arm.qpos)}
    opening = (values["fr_joint7"]+.01)/.055
    task = SimpleNamespace(box=SimpleNamespace(get_functional_point=lambda *_:sapien.Pose(bottom)),
                           target_box=SimpleNamespace(get_functional_point=lambda *_:sapien.Pose(top)),
                           is_right_gripper_open=lambda: opening > .8)
    return [seed,x,y,tx,ty,opening,max_z-initial[2],*map(float,bottom-top),int(check(task))]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream",type=Path)
    args=parser.parse_args()
    root=Path("results/heldout")
    check=predicate(args.upstream,TWIN,"envs/handover_block.py","handover_block","check_success")
    data=np.load(root/"handoff-controls.npz")
    with (root/"twin-actuated.csv").open("w") as output:
        writer=csv.writer(output)
        writer.writerow(["seed","x","y","target_x","target_y","right_open_fraction","max_lift_m",
                         "dx_m","dy_m","dz_m","success"])
        for seed,commands in zip(data["seeds"],data["commands"]):
            writer.writerow(trial(args.upstream,int(seed),commands,check))
            output.flush()
