"""One free payload, one scene, with contact-gated transfer and drawer storage."""

import mujoco as mj
import numpy as np

from .contracts import TRANSFER, RECEIVER_HOLDS
from ..tabletop.run import Controller, pose, script, contacts, CLOSED, OPEN
from ..tabletop.scene import build
from ..tabletop.vision import estimate_x
from ..tabletop.language import plan, COMMANDS


def run(
    seed,
    weights,
    transport=None,
    miss=False,
    observer=None,
    directory=None,
    experience=None,
    fault=None,
):
    offset = np.random.default_rng(seed).uniform(-0.013, 0.013)
    m = build("handoff_store", offset)
    d = mj.MjData(m)
    controller = Controller(m, d)
    home, stages = script("handoff", 0.22 + offset)
    previous = controller.solve(home)
    ids = m.actuator_trnid[:, 0]
    d.qpos[m.jnt_qposadr[ids]] = previous
    d.ctrl[:] = previous
    mj.mj_forward(m, d)
    x = estimate_x(m, d, "handoff")
    word = next(word for word, task in COMMANDS.items() if task == "handoff")
    targets = plan(weights, word, x)
    from .state import StageStore

    store = StageStore(directory, m, d, controller) if directory else None
    from .tracking import TrackingGuard

    guard = TrackingGuard()
    arm_mask = np.array(["finger" not in m.joint(i).name for i in ids])
    history = []

    def move(name, left, right):
        nonlocal previous
        restored = store.restore(len(history), name) if store else None
        if restored is None:
            target = controller.solve([left, right])
            for tick in range(320):
                t = min(1.0, (tick + 1) / 210)
                t = t * t * (3 - 2 * t)
                q = (1 - t) * previous + t * target
                if tick % 4 == 0:
                    guard.observe(
                        d.time, d.qpos[m.jnt_qposadr[ids[arm_mask]]], q[arm_mask]
                    )
                    d.ctrl[:] = transport(m, d, q) if transport else q
                mj.mj_step(m, d)
            if store:
                store.save(len(history), name, target)
        else:
            target = restored
        previous = target
        record = dict(
            restored=restored is not None,
            stage=name,
            object="payload",
            sim_time=float(d.time),
            position=d.body("payload").xpos.tolist(),
            left=contacts(m, d, "left", "block"),
            right=contacts(m, d, "right", "block"),
            rail=float(d.joint("rail").qpos[0]),
        )
        history.append(record)
        if observer:
            observer(record)
        return record

    move("settle", *home)
    for i, (name, _, _) in enumerate(stages[:9]):
        left, right = targets[i].copy()
        if name == "giver_release" and fault == "receiver_slip":
            right[3] = OPEN
        if not np.isfinite([left, right]).all():
            raise ValueError("nonfinite policy prediction")
        if name == "receiver_pinch":
            first = right.copy()
            if experience and experience.get("action") == "realign_pinch":
                first[:2] = d.body("payload").xpos[:2] + [0.032, 0]
            if miss:
                first[3] = OPEN
            state = move("receiver_probe", left, first)
            if not state["right"]:
                if not state["left"]:
                    raise RuntimeError("lost payload before transfer")
                right[:2] = d.body("payload").xpos[:2] + [0.032, 0]
                state = move("receiver_realign_pinch", left, right)
            TRANSFER.check(state)
        else:
            state = move(name, left, right)
        if name == "giver_release":
            RECEIVER_HOLDS.check(state)
    carry = pose(x + 0.032, -0.14, 0.32, CLOSED)
    move("carry", home[0], carry)
    handle = d.geom("handle").xpos.copy()
    move("approach_handle", pose(*handle), carry)
    move("pinch_handle", pose(*handle, CLOSED), carry)
    pull = pose(handle[0] - 0.09, *handle[1:], CLOSED)
    if fault == "rail_jam":
        m.dof_damping[m.jnt_dofadr[m.joint("rail").id]] = 1e5
    state = move("pull", pull, carry)
    if not state["right"]:
        raise RuntimeError("receiver lost payload while opening drawer")
    if state["rail"] <= 0.065:
        raise RuntimeError("drawer opening failed")
    center = d.body("drawer").xpos.copy()
    # Account for the off-centre grasp established during transfer.
    delta = d.site("right").xpos - d.body("payload").xpos
    above = pose(
        center[0] + delta[0] - 0.006, center[1] - 0.04 + delta[1], 0.32, CLOSED
    )
    move("over_tray", pull, above)
    lower = above.copy()
    lower[2] = center[2] + 0.022 + delta[2]
    move("lower", pull, lower)
    floor = {m.geom("floor").id, m.geom("block").id}
    if not (history[-1]["right"] or any(set(c.geom) == floor for c in d.contact)):
        raise RuntimeError("release requires tray support or a controlled payload")
    lower[3] = OPEN
    move("release", pull, lower)
    above[3] = OPEN
    state = move("clear", pull, above)
    position = d.body("payload").xpos - d.body("drawer").xpos
    extent = abs(d.body("payload").xmat.reshape(3, 3)) @ m.geom("block").size
    supported = any(
        set(c.geom) == {m.geom("floor").id, m.geom("block").id} for c in d.contact
    )
    success = (
        supported
        and np.all(abs(position[:2]) + extent[:2] < [0.062, 0.092])
        and np.linalg.norm(d.joint("payload_free").qvel) < 0.1
        and not state["right"]
    )
    return dict(
        task="handoff_store",
        seed=seed,
        success=int(success),
        supported=supported,
        peak_arm_tracking_error_rad=guard.peak,
        local_position=position.tolist(),
        tools=[r["stage"] for r in history],
        trace=history,
    )
