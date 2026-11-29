"""Run target-only X5 layouts with the native Isaac Sim 5.1 CPU PhysX interface.

Invoke Kit with physics.kit and --exec this file. Provide AITACHI_PROJECT and
ROBODOJO_ROOT in the environment. A new USD stage is built for every layout.
"""
import csv
import json
import math
import omni.physics.tensors as tensors
import os
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import omni.physx as physx
from pxr import Gf, Usd, UsdGeom, UsdPhysics, UsdUtils

project = Path(os.environ["AITACHI_PROJECT"])
sys.path.insert(0, str(project / "scripts/benchmarks"))
from upstream import DOJO, predicate


def place(stage, path, asset, position, orientation):
    node = UsdGeom.Xform.Define(stage, path)
    node.GetPrim().GetReferences().AddReference(str(asset))
    # Use a single transform so equivalent transforms from the referenced root
    # do not compose with the requested world pose.
    matrix = Gf.Matrix4d(1.)
    matrix.SetRotate(Gf.Quatd(float(orientation[0]), Gf.Vec3d(*orientation[1:])))
    matrix.SetTranslateOnly(Gf.Vec3d(*position))
    node.MakeMatrixXform().Set(matrix)
    return node.GetPrim()


def measured(path):
    state = physx.get_physx_interface().get_rigidbody_transformation(path)
    if not state["ret_val"]:
        raise RuntimeError("missing rigid body " + path)
    return np.array(list(state["position"]))


def rollout(root, layout, commands, score):
    assets = root / "Assets"
    target = next(o for group in layout["Rigid"].values() for o in group if o.get("label") == "target")
    category = target["category"]
    folder = assets / f"Object/RoboDojo/Rigid/{category}/{target['category_idx']:05d}"
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage,1.)
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdPhysics.Scene.Define(stage,"/physics")
    table = UsdGeom.Cube.Define(stage,"/table")
    table.CreateSizeAttr(1.)
    table.AddTranslateOp().Set(Gf.Vec3d(0,-.05,.74))
    table.AddScaleOp().Set(Gf.Vec3f(1.4,1.1,.05))
    UsdPhysics.CollisionAPI.Apply(table.GetPrim())
    obj = place(stage,"/target",folder/"object.usdz",target["default_pos"],target["default_ori"])
    UsdPhysics.MassAPI.Apply(obj).CreateMassAttr(target["physics"]["mass"])
    for side,x in (("left",-.3),("right",.3)):
        arm = "/" + side
        place(stage,arm,assets/"Robots/x5/ARX.usd",[x,-.45,.765],[math.sqrt(.5),0,0,math.sqrt(.5)])
        # Anchor the base link to the world at the specified bench extrinsic.
        anchor = UsdPhysics.FixedJoint.Define(stage, arm + "/mount")
        anchor.CreateBody1Rel().SetTargets([arm + "/base_link"])
        anchor.CreateLocalPos0Attr(Gf.Vec3f(x,-.45,.765))
        anchor.CreateLocalRot0Attr(Gf.Quatf(math.sqrt(.5),0,0,math.sqrt(.5)))
    cache = UsdUtils.StageCache.Get()
    sid = cache.Insert(stage)
    sim = physx.get_physx_simulation_interface()
    sim.attach_stage(sid.ToLongInt())
    elapsed = 0.
    def advance():
        nonlocal elapsed
        sim.simulate(.004,elapsed)
        sim.fetch_results()
        elapsed += .004
    for _ in range(100):
        advance()
    view = tensors.create_simulation_view("numpy", sid.ToLongInt())
    arms = [view.create_articulation_view("/"+side+"/base_link") for side in ("left","right")]
    indices = np.array([0],dtype=np.int32)
    permutations = [[int(n.removeprefix("joint"))-1 for n in arm.shared_metatype.dof_names] for arm in arms]
    assert all(sorted(p) == list(range(8)) for p in permutations)
    initial = measured("/target")
    wrist = measured("/left/link6")
    peak = initial[2]
    max_wrist = 0.
    # Settle, approach, pinch, lift (four source stages, each 0.64 seconds).
    for q in commands[:320]:
        values = np.r_[q[:6],q[7:9],q[9:15],q[16:18]]
        for side,(arm,permutation) in enumerate(zip(arms,permutations)):
            wanted = values[side*8:side*8+8][permutation]
            limits = arm.get_dof_limits()[0]
            arm.set_dof_position_targets(np.clip(wanted,limits[:,0],limits[:,1]).astype(np.float32)[None,:],indices)
        advance()
        advance()
        peak = max(peak,measured("/target")[2])
        max_wrist = max(max_wrist,float(np.linalg.norm(measured("/left/link6")-wrist)))
    final = measured("/target")
    poses = SimpleNamespace(get_instance_name=lambda **_: "target",get_instance_pose=lambda **_:(final,None))
    state = SimpleNamespace(layout_manager=poses,pre_state=[{"target":{"pose":initial}}])
    result = score(state,dict(env_idx=0,label="target",z_threshold=.1))
    del arms, arm, view
    sim.detach_stage()
    cache.Erase(sid)
    return [category, initial[2], final[2],peak-initial[2],max_wrist,int(result)]


def main():
    root = Path(os.environ["ROBODOJO_ROOT"])
    score = predicate(root, DOJO, "env/reward_manager/func_parser.py","Func_Parser","is_lift")
    out = project/"results/heldout"
    data = np.load(out/"handoff-controls.npz")
    hold_control = os.environ.get("AITACHI_HOLD_CONTROL") == "1"
    filename = "dojo-home.csv" if hold_control else "dojo-actuated.csv"
    with (out/filename).open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["layout","source_seed","category","initial_z_m","final_z_m","max_lift_m","wrist_travel_m","success"])
        for i in range(16):
            layout = json.loads((root/f"Assets/Eval_Layout/RoboDojo/arx_x5/0/general_pickup_{i}.json").read_text())
            commands = data["commands"][i]
            if hold_control:
                commands = np.zeros_like(commands)
                commands[:,[7,8,16,17]] = .033
            row = rollout(root,layout,commands,score)
            writer.writerow([i,int(data["seeds"][i]),*row])
            f.flush()


try:
    main()
except BaseException:
    traceback.print_exc()
    sys.stderr.flush()
    os._exit(1)
os._exit(0)
