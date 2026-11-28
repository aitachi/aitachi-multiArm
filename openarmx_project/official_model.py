"""Step vendor V10 skeleton in MuJoCo using the public expanded URDF."""
import argparse
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

import mujoco
import numpy as np


def main():
    p = argparse.ArgumentParser()
    p.add_argument("urdf", type=Path)
    args = p.parse_args()
    model_xml = ET.parse(args.urdf)
    # Keep vendor kinematics, limits, masses and inertias. The mesh-free check
    # avoids an asset dependency and deliberately excludes collision geometry.
    for link in model_xml.findall("./link"):
        for part in [*link.findall("visual"), *link.findall("collision")]:
            link.remove(part)
    urdf_model = mujoco.MjModel.from_xml_string(ET.tostring(model_xml.getroot(), encoding="unicode"))
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "model.xml"
        mujoco.mj_saveLastXML(str(path), urdf_model)
        doc = ET.parse(path).getroot()
    ET.SubElement(doc, "option", timestep=".002", gravity="0 0 0", integrator="implicitfast")
    motors = ET.SubElement(doc, "actuator")
    names = [f"openarmx_{side}_joint{i}" for side in ("left", "right") for i in range(1, 8)]
    for name in names:
        ET.SubElement(motors, "position", joint=name, kp="30", kv="4",
                      forcelimited="true", forcerange="-8 8")
    model = mujoco.MjModel.from_xml_string(ET.tostring(doc, encoding="unicode"))
    data = mujoco.MjData(model)
    indices = np.array([model.joint(n).qposadr[0] for n in names])
    ranges = np.array([model.joint(n).range for n in names])
    data.qpos[indices] = np.clip(0., ranges[:, 0], ranges[:, 1])
    initial = data.qpos[indices].copy()
    target = np.clip(initial + .06, ranges[:, 0], ranges[:, 1])
    target = np.where(abs(target-initial) < .03, np.clip(initial-.06, ranges[:, 0], ranges[:, 1]), target)
    data.ctrl[:] = target
    mujoco.mj_forward(model, data)
    mujoco.mj_step(model, data, nstep=500)
    actual = data.qpos[indices]
    assert np.isfinite(actual).all() and np.max(abs(actual-target)) < .025
    print(json.dumps(dict(actuated_joints=model.nu, total_scalar_qpos=model.nq,
                          sim_seconds=data.time, max_error_rad=float(np.max(abs(actual-target))),
                          max_motion_rad=float(np.max(abs(actual-initial))), mesh_collisions=False)))


if __name__ == "__main__":
    main()
