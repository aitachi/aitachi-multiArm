"""Two independent contact-driven regrasp cycles using four compliant finger pads.

Mocap bodies prescribe wrist trajectories. The free parcel moves only through
gravity and collisions. The raised support gives the fingers room to withdraw.
"""
import csv
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco as mj
import numpy as np

BASE = .045
HY, HZ = .028, .022
ARM_X = .055


def model(mass, friction, force):
    bodies, servos, welds = [], [], []
    for arm in (-1, 1):
        fingers = []
        for sign in (-1, 1):
            name = f"p{arm}_{sign}"
            fingers.append(f'<body><joint name="{name}" type="slide" axis="0 {sign} 0" damping="1"/>'
                           f'<geom name="{name}" type="box" size=".009 .003 .006" mass=".012"/></body>')
            servos.append(f'<position joint="{name}" kp="1800" forcerange="-{force} {force}"/>')
        bodies.append(f'<body mocap="true" name="goal{arm}" pos="{arm*ARM_X} 0 .1"/>')
        bodies.append(f'<body name="wrist{arm}" pos="{arm*ARM_X} 0 .1"><freejoint/>'
                      f'<inertial pos="0 0 0" mass=".15" diaginertia=".0003 .0003 .0003"/>'
                      f'{"".join(fingers)}</body>')
        welds.append(f'<weld body1="goal{arm}" body2="wrist{arm}" solref=".008 1"/>')
    xml = f"""<mujoco><option timestep=".002" cone="elliptic" iterations="60"/>
    <default><geom friction="{friction} .003 .0001" condim="4" solref=".007 1"/></default>
    <worldbody><geom name="floor" type="plane" size="1 1 .01"/>
    <geom name="stand" type="box" size=".038 .057 {BASE/2}" pos="0 0 {BASE/2}"/>
    <body name="box" pos="0 0 {BASE+HZ}"><freejoint/><geom name="parcel" type="box"
    size=".073 {HY} {HZ}" mass="{mass}"/></body>{"".join(bodies)}</worldbody>
    <equality>{"".join(welds)}</equality><actuator>{"".join(servos)}</actuator></mujoco>"""
    return mj.MjModel.from_xml_string(xml)


def trial(case):
    seed, method, condition = case
    rng = np.random.default_rng(seed)
    mass = rng.uniform(.10,.40) if condition == "nominal" else rng.uniform(.30,.85)
    friction = rng.uniform(.25,.85) if condition == "nominal" else rng.uniform(.12,.35)
    offset = rng.uniform(-.005,.005)
    force = {"light":1., "firm":4.}[method]
    m = model(mass,friction,force)
    d = mj.MjData(m)
    d.qpos[1] = offset
    for aid in range(m.nu):
        d.qpos[m.jnt_qposadr[m.actuator_trnid[aid,0]]] = .05
    mj.mj_forward(m,d)
    hits = set()
    geom = m.geom("parcel").id
    def hold(z, angle, gap, frames):
        nonlocal hits
        pos = d.mocap_pos[0,2]
        start = 2*math.atan2(d.mocap_quat[0,1],d.mocap_quat[0,0])
        initial = d.ctrl[0]
        for i in range(frames):
            w = min(1.,(i+1)/max(1,frames*.80))
            w = w*w*(3-2*w)
            theta = start + (angle-start)*w
            d.mocap_pos[:,2] = pos+(z-pos)*w
            d.mocap_quat[:] = [math.cos(theta/2),math.sin(theta/2),0,0]
            d.ctrl[:] = initial+(gap-initial)*w
            mj.mj_step(m,d)
        hits = {m.geom(int(b if a==geom else a)).name for c in d.contact if c.dist<=0
                for a,b in [c.geom] if geom in (a,b)}
    d.ctrl[:] = .05
    hold(BASE+HZ,0,.05,160)
    contact, lifts, landed, released, angle_ok = [], [], [], [], []
    for halfwidth, height, endheight in ((HY,HZ,HY),(HZ,HY,HZ)):
        hold(BASE+height,0,.05,180)
        hold(BASE+height,0,halfwidth-.003,160)
        contact.append(all(f"p{arm}_{sgn}" in hits for arm in (-1,1) for sgn in (-1,1)))
        hold(.15,0,halfwidth-.003,240)
        lifts.append(d.body("box").xpos[2] > BASE+height+.035 and "stand" not in hits)
        hold(.15,np.pi/2,halfwidth-.003,360)
        hold(BASE+endheight-.001,np.pi/2,halfwidth-.003,260)
        landed.append("stand" in hits and np.linalg.norm(d.qvel[:3])<.01)
        # The initially downward label normal should face sideways, then upwards.
        label = -d.body("box").xmat.reshape(3,3)[:,2]
        expected = np.array([0,1,0]) if not angle_ok else np.array([0,0,1])
        angle_ok.append(float(label @ expected) >= math.cos(math.radians(12)))
        hold(BASE+endheight-.001,np.pi/2,.055,140)
        # Retract along the two ends before reorienting, avoiding a pad sweep through the box.
        for _ in range(90):
            d.mocap_pos[:,0] += np.array([-1.,1.])*.0006
            mj.mj_step(m,d)
        hold(BASE+endheight+.055,0,.055,170)
        released.append("stand" in hits and not any(h.startswith("p") for h in hits))
        d.mocap_pos[:,0] = [-ARM_X,ARM_X]
    hold(.15,0,.055,180)
    center = d.body("box").xpos
    label_cosine = -d.body("box").xmat.reshape(3,3)[2,2]
    tilt = np.degrees(np.arccos(np.clip(label_cosine,-1,1)))
    drift = np.linalg.norm(center[:2])
    speed = np.linalg.norm(d.qvel[:3])
    passed = all(contact+lifts+landed+released+angle_ok) and tilt<=12 and drift<=.015 and speed<.01 and "stand" in hits
    return dict(seed=seed,method=method,condition=condition,turn1=int(angle_ok[0]),turn2=int(angle_ok[1]),mass_kg=mass,friction=friction,offset_m=offset,force_limit_N=force,
                grip1=int(contact[0]),lift1=int(lifts[0]),support1=int(landed[0]),release1=int(released[0]),
                grip2=int(contact[1]),lift2=int(lifts[1]),support2=int(landed[1]),release2=int(released[1]),
                label_tilt_deg=tilt,drift_m=drift,final_speed_m_s=speed,success=int(passed))


if __name__ == "__main__":
    cases=[(seed,method,condition) for seed in range(18000,18100)
           for condition in ("nominal","slick_heavy") for method in ("light","firm")]
    with ProcessPoolExecutor(8) as pool, Path("results/heldout/parcel.csv").open("w") as output:
        for i,row in enumerate(pool.map(trial,cases)):
            if i==0:
                writer=csv.DictWriter(output,fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
