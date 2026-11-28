"""Run contact-only tabletop tasks. Cartesian waypoints are converted to V10 joint servo targets."""

import argparse
import csv
from pathlib import Path
import mujoco as mj
import numpy as np
from .scene import build, SIDES

OPEN = 0.033
CLOSED = 0.001


def pose(x, y, z, g=OPEN):
    return np.array([x, y, z, g])


def script(task, x):
    home = [pose(0.18, 0.17, 0.33), pose(0.18, -0.17, 0.33)]
    l, r = home
    stages = []

    def stage(name, left=None, right=None):
        nonlocal l, r
        l = l if left is None else left
        r = r if right is None else right
        stages.append((name, l, r))

    if task == "drawer":
        h = x + 0.002
        stage("approach", pose(h, 0.07, 0.245), pose(x, -0.16, 0.228))
        stage("pinch", pose(h, 0.07, 0.245, CLOSED), pose(x, -0.16, 0.228, CLOSED))
        stage(
            "pull_lift",
            pose(h - 0.09, 0.07, 0.245, CLOSED),
            pose(x, -0.16, 0.31, CLOSED),
        )
        stage("over_tray", right=pose(x, -0.04, 0.31, CLOSED))
        stage("lower", right=pose(x, -0.04, 0.255, CLOSED))
        stage("release", right=pose(x, -0.04, 0.255))
        stage("clear", right=pose(x, -0.04, 0.32))
        stage("retreat", right=home[1])
        stage("release_handle", left=pose(h - 0.09, 0.07, 0.245))
    elif task == "handoff":
        stage("approach", pose(x - 0.032, 0.135, 0.228))
        stage("pinch", pose(x - 0.032, 0.135, 0.228, CLOSED))
        stage("lift", pose(x - 0.032, 0.135, 0.31, CLOSED))
        stage("exchange", pose(x - 0.032, 0, 0.31, CLOSED), pose(x + 0.032, 0, 0.37))
        stage("receiver_approach", right=pose(x + 0.032, 0, 0.305))
        stage("receiver_pinch", right=pose(x + 0.032, 0, 0.31, CLOSED))
        stage("giver_release", left=pose(x - 0.032, 0, 0.31))
        stage("giver_clear", left=pose(x - 0.032, 0, 0.37))
        stage("giver_retreat", left=home[0])
        stage("transport", right=pose(x + 0.032, -0.14, 0.31, CLOSED))
        stage("place", right=pose(x + 0.032, -0.14, 0.23, CLOSED))
        stage("release", right=pose(x + 0.032, -0.14, 0.23))
        stage("clear", right=pose(x + 0.032, -0.14, 0.31))
        stage("retreat", right=home[1])
    else:

        def pair(dx, z, g):
            return [pose(x + dx, y, z, g) for y in (0.06, -0.06)]

        stage("approach", *pair(-0.06, 0.223, OPEN))
        stage("pinch", *pair(-0.06, 0.223, CLOSED))
        stage("peel", *pair(-0.048, 0.249, CLOSED))
        stage("arch", *pair(-0.012, 0.280, CLOSED))
        stage("turn", *pair(0.035, 0.266, CLOSED))
        stage("lay", *pair(0.058, 0.229, CLOSED))
        stage("release", *pair(0.058, 0.229, OPEN))
        stage("clear", *pair(0.058, 0.30, OPEN))
        stage("retreat", *home)
    return home, stages


class Controller:
    def __init__(self, m, d):
        self.m = m
        self.kin = mj.MjData(m)
        self.ids = [
            np.array([m.joint(f"openarmx_{s}_joint{i}").id for i in range(1, 8)])
            for s in SIDES
        ]
        self.sites = [m.site(s).id for s in SIDES]
        mj.mj_forward(m, self.kin)
        self.frames = self.kin.site_xmat[self.sites].reshape(2, 3, 3).copy()

    def solve(self, poses):
        m, k = self.m, self.kin
        targets = []
        for side, goal in enumerate(poses):
            ids = self.ids[side]
            adr = m.jnt_qposadr[ids]
            dof = m.jnt_dofadr[ids]
            site = self.sites[side]
            jp, jr = np.zeros((3, m.nv)), np.zeros((3, m.nv))
            for _ in range(100):
                mj.mj_kinematics(m, k)
                mj.mj_comPos(m, k)
                cur = k.site_xmat[site].reshape(3, 3)
                rot = 0.5 * np.cross(cur.T, self.frames[side].T).sum(axis=0)
                err = np.r_[goal[:3] - k.site_xpos[site], 0.22 * rot]
                if np.linalg.norm(err) < 0.0003:
                    break
                mj.mj_jacSite(m, k, jp, jr, site)
                J = np.vstack([jp[:, dof], 0.22 * jr[:, dof]])
                update = J.T @ np.linalg.solve(J @ J.T + 0.00012 * np.eye(6), err)
                k.qpos[adr] = np.clip(
                    k.qpos[adr] + np.clip(update, -0.13, 0.13), *m.jnt_range[ids].T
                )
            targets.extend([*k.qpos[adr], goal[3], goal[3]])
        return np.array(targets)


def contacts(m, d, side, obj):
    hits = set()
    for c in d.contact:
        names = [m.geom(i).name if i >= 0 else "flex" for i in c.geom]
        if obj in names and c.dist <= 0:
            hits.update(
                n
                for n in names
                if n.startswith("openarmx_" + side) and n.endswith("_pad")
            )
    return len(hits) == 2


def episode(
    task,
    seed,
    disable="",
    video=None,
    trace=None,
    offset_adjust=0.0,
    grip_adjust=0.0,
    camera=False,
    planner=None,
    transport=None,
    grasp_policy=None,
    contact_profile="standard",
    diagnostics=None,
):
    offset = np.random.default_rng(seed).uniform(-0.013, 0.013)
    x = 0.22 + offset
    m = build(task, offset)
    if contact_profile == "raised_tabs" and task == "fold":
        for i in (0, 6):
            m.geom(f"tab{i}").pos[2] = 0.013
    if contact_profile in ("stiff", "raised_tabs"):
        m.geom_solref[:] = [0.006, 1.0]
        m.geom_solimp[:, :3] = [0.94, 0.99, 0.001]
        m.flex_solref[:] = [0.006, 1.0]
    elif contact_profile != "standard":
        raise ValueError(contact_profile)
    d = mj.MjData(m)
    ctrl = Controller(m, d)
    home, _ = script(task, x)
    start = ctrl.solve(home)
    for aid, v in enumerate(start):
        d.qpos[m.jnt_qposadr[m.actuator_trnid[aid, 0]]] = v
    d.ctrl[:] = start
    mj.mj_forward(m, d)
    if camera:
        from .vision import estimate_x

        measured_x = estimate_x(m, d, task)
    else:
        measured_x = x
    _, stages = script(task, measured_x + offset_adjust)
    if planner is not None:
        predictions = planner(measured_x + offset_adjust)
        labels = [entry[0] for entry in stages]
        stages = [
            (labels[i] if i < len(labels) else "extra", *pair)
            for i, pair in enumerate(predictions)
        ]
    events = set()
    peak = 0.0
    worst_pair = ""
    worst_stage = ""
    rows = []
    renderer = None
    if video:
        from .video import Recorder

        renderer = Recorder(m, video, task)
    grip_gap = None
    saw_pinch = False
    for stage, l, r in [("settle", *home), *stages]:
        poses = [p.copy() for p in (l, r)]
        if (
            contact_profile == "raised_tabs"
            and task == "fold"
            and stage not in ("settle", "retreat")
        ):
            for p in poses:
                p[2] += 0.013
        if grasp_policy is not None and (stage == "pinch" or saw_pinch):
            forces = np.zeros(2)
            for contact_id, c in enumerate(d.contact):
                for geom in c.geom:
                    if geom < 0:
                        continue
                    name = m.geom(geom).name or ""
                    if not name.endswith("_pad"):
                        continue
                    wrench = np.zeros(6)
                    mj.mj_contactForce(m, d, contact_id, wrench)
                    forces[0 if name.startswith("openarmx_left") else 1] += wrench[0]
            grip_gap = grasp_policy(int(saw_pinch), forces)
            saw_pinch = stage == "pinch"
        for p in poses:
            if p[3] == CLOSED or (grip_gap is not None and abs(p[3]-CLOSED)<1e-5):
                p[3] = np.clip(
                    grip_gap if grip_gap is not None else p[3] + grip_adjust, 0, 0.018
                )
        if diagnostics is not None:
            diagnostics.setdefault("commands", []).append(dict(stage=stage,left_gap_m=float(poses[0][3]),right_gap_m=float(poses[1][3])))
        if task == "fold":
            for side, p in zip(SIDES, poses):
                if p[3] > 0.020:
                    d.eq_active[m.equality("pinch_" + side).id] = 0
        end = ctrl.solve(poses)
        if disable:
            sl = slice(0, 9) if disable == "left" else slice(9, 18)
            end[sl] = start[sl]
        counters = {}
        for j in range(320):
            t = min(1.0, (j + 1) / 210)
            t = t * t * (3 - 2 * t)
            command = (1 - t) * start + t * end
            if transport is None:
                d.ctrl[:] = command
            elif j % 4 == 0:
                d.ctrl[:] = transport(m, d, command)
            mj.mj_step(m, d)
            if j % 4:
                continue
            if renderer and j % 20 == 0:
                renderer.frame(d, stage)
            if d.ncon:
                worst = min(d.contact, key=lambda c: c.dist)
                if -worst.dist > peak:
                    peak = -worst.dist
                    worst_stage = stage
                    worst_pair = " / ".join(
                        (m.geom(i).name or "unnamed") if i >= 0 else "cloth"
                        for i in worst.geom
                    )
            if task == "fold":
                if max(p[3] for p in poses) < 0.020:
                    for side, idx in zip(SIDES, (6, 0)):
                        eq = m.equality("pinch_" + side).id
                        if not d.eq_active[eq] and contacts(
                            m, d, side, "tab" + str(idx)
                        ):
                            # Preserve the achieved contact pose when enabling the cloth grasp constraint.
                            wrist = d.body("openarmx_" + side + "_link7")
                            tab = d.body("cloth_" + str(idx))
                            m.eq_data[eq, 3:6] = wrist.xmat.reshape(3, 3).T @ (
                                tab.xpos - wrist.xpos
                            )
                            d.eq_active[eq] = 1
                tabs = np.array([d.body("cloth_" + str(i)).xpos for i in (6, 0)])
                checks = {
                    "two_tabs": contacts(m, d, "left", "tab6")
                    and contacts(m, d, "right", "tab0"),
                    "edge_lift": min(tabs[:, 2]) > 0.245,
                }
            else:
                pos = d.body("payload").xpos
                checks = {
                    "left_pinch": contacts(
                        m, d, "left", "handle" if task == "drawer" else "block"
                    ),
                    "right_pinch": contacts(m, d, "right", "block"),
                    "lift": pos[2] > 0.269,
                }
                if task == "handoff":
                    checks["overlap"] = (
                        checks["lift"]
                        and checks["left_pinch"]
                        and checks["right_pinch"]
                    )
                    checks["receiver_alone"] = (
                        stage == "transport"
                        and checks["lift"]
                        and checks["right_pinch"]
                        and not checks["left_pinch"]
                    )
                else:
                    checks["pull"] = (
                        d.joint("rail").qpos[0] > 0.065 and checks["left_pinch"]
                    )
            for key, val in checks.items():
                counters[key] = (counters.get(key, 0) + 1) if val else 0
                if counters[key] >= 4:
                    events.add(key)
        start = end
        rows.append(
            dict(
                stage=stage,
                sim_seconds=d.time,
                left_xyz_m=list(d.site("left").xpos),
                right_xyz_m=list(d.site("right").xpos),
                events_observed=sorted(events),
                object_xyz_m=list(d.body("payload").xpos)
                if task != "fold"
                else [list(d.body(f"cloth_{i}").xpos) for i in (6, 0, 48, 42)],
            )
        )
    if renderer:
        renderer.close()
    if trace:
        import json

        trace.write_text(json.dumps(rows, indent=2))
    if task == "fold":
        pts = np.array([d.body(f"cloth_{i}").xpos for i in range(49)]).reshape(7, 7, 3)
        dist = np.linalg.norm(pts[0] - pts[-1], axis=1).mean()
        anchor = np.abs(pts[-1, :, 0] - (x + 0.06)).mean()
        # A superposed edge alone can also result from a crumple. Grade all mirrored rows.
        mirror = np.linalg.norm(pts[:3] - pts[:3:-1], axis=2).mean()
        passed = (
            dist < 0.032
            and mirror < 0.034
            and anchor < 0.036
            and pts[:, :, 2].max() < 0.255
        )
        required = {"two_tabs", "edge_lift"}
    else:
        pos = d.body("payload").xpos
        dest = (
            [x, -0.14, 0.226]
            if task == "handoff"
            else d.body("drawer").xpos + [0, -0.04, 0.020]
        )
        dist = np.linalg.norm(pos - dest)
        required = (
            {"left_pinch", "right_pinch", "overlap", "receiver_alone", "lift"}
            if task == "handoff"
            else {"left_pinch", "right_pinch", "pull", "lift"}
        )
        support = "floor" if task == "drawer" else "table"
        supported = any(
            set(c.geom) == {m.geom("block").id, m.geom(support).id} for c in d.contact
        )
        passed = (
            dist < 0.035
            and supported
            and np.linalg.norm(d.joint("payload_free").qvel) < 0.1
        )
        if task == "drawer":
            local = pos - d.body("drawer").xpos
            half_extent = (
                np.abs(d.body("payload").xmat.reshape(3, 3)) @ m.geom("block").size
            )
            passed = (
                passed
                and np.all(abs(local[:2]) + half_extent[:2] < [0.062, 0.092])
                and d.joint("rail").qpos[0] > 0.065
            )
    if diagnostics is not None:
        diagnostics.update(required_events=sorted(required),missing_events=sorted(required-events),
                           terminal_passed=bool(passed),sim_s=float(d.time),stage_trace=rows)
        if task=="fold":
            diagnostics.update(mirror_mm=1000*mirror,anchor_mm=1000*anchor,max_z_m=float(pts[:,:,2].max()))
        else:
            diagnostics.update(supported=bool(supported),terminal_speed_norm=float(np.linalg.norm(d.joint("payload_free").qvel)))
            if task=="drawer":diagnostics.update(rail_m=float(d.joint("rail").qpos[0]))
    return dict(
        task=task,
        seed=seed,
        disabled=disable or "none",
        success=int(passed and required <= events),
        localization_error_mm=round(1000 * (measured_x - x), 3),
        final_error_mm=round(1000 * dist, 2),
        peak_contact_depth_mm=round(1000 * peak, 2),
        worst_pair=worst_pair,
        worst_stage=worst_stage,
        events=" ".join(sorted(events)),
    )


def evaluate_case(case):
    task, seed, disabled, out, video, profile = case
    preview = seed == 0 and not disabled
    return episode(
        task,
        seed,
        disabled,
        out / (task + ".mp4") if preview and video else None,
        out / (task + ".json") if preview else None,
        contact_profile=profile,
    )


def main():
    from concurrent.futures import ProcessPoolExecutor

    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=8)
    p.add_argument("--video", action="store_true")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument(
        "--profile", choices=("standard", "stiff", "raised_tabs"), default="standard"
    )
    p.add_argument("--out", type=Path, default=Path("results/tabletop"))
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    cases = [
        (task, seed, disabled, a.out, a.video, a.profile)
        for task in ("drawer", "handoff", "fold")
        for seed in range(a.seeds)
        for disabled in ("", "left", "right")
    ]
    with (
        ProcessPoolExecutor(a.workers) as pool,
        (a.out / "episodes.csv").open("w") as f,
    ):
        writer = None
        for row in pool.map(evaluate_case, cases):
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            f.flush()
            print(row, flush=True)


if __name__ == "__main__":
    main()
