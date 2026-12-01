"""V10 kinematics/inertias, primitive geometry, normal gravity and passive task objects."""

from pathlib import Path
import xml.etree.ElementTree as ET
import mujoco as mj

SIDES = ("left", "right")
TABLE = 0.21


def add(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})


def build(task, offset):
    root = ET.parse(Path(__file__).with_name("v10_skeleton.xml")).getroot()
    add(
        root,
        "option",
        timestep=".002",
        integrator="implicitfast",
        iterations="50",
        cone="elliptic",
    )
    visual = add(root, "visual")
    add(
        visual,
        "headlight",
        ambient=".38 .38 .38",
        diffuse=".28 .28 .28",
        specular="0 0 0",
    )
    world = root.find("worldbody")
    actuators = add(root, "actuator")
    add(world, "camera", name="top", pos=".22 0 .85", quat="1 0 0 0", fovy="38")
    add(
        world,
        "light",
        pos=".3 .1 1.4",
        diffuse=".22 .22 .22",
        specular="0 0 0",
        dir="0 0 -1",
    )
    add(
        world,
        "geom",
        name="table",
        type="box",
        pos=".29 0 .19",
        size=".26 .42 .02",
        rgba=".24 .31 .35 1",
    )
    for side in SIDES:
        prefix = f"openarmx_{side}_"
        for i in range(1, 8):
            body = root.find(f".//body[@name='{prefix}link{i}']")
            joint = body.find("joint")
            joint.set("damping", "1")
            child = body.find("body")
            end = child.get("pos")
            add(
                body,
                "geom",
                name=f"{side}_link{i}",
                type="capsule",
                fromto="0 0 0 " + end,
                size=".018",
                contype="2",
                conaffinity="1",
                rgba=".24 .31 .39 1" if side == "left" else ".39 .47 .56 1",
            )
            add(actuators, "position", joint=joint.get("name"), kp="1000", kv="50")
            body.set("gravcomp", "1")
        add(body, "site", name=side, pos="0 0 .146", size=".002")
        for finger in body.findall("body"):
            joint = finger.find("joint")
            add(
                finger,
                "geom",
                name=finger.get("name") + "_pad",
                type="box",
                pos="0 0 .031",
                size=".010 .004 .011",
                friction="1.5 .03 .001",
                condim="4",
                rgba=".17 .19 .22 1",
            )
            add(actuators, "position", joint=joint.get("name"), kp="1200", kv="3")
    x = 0.22 + offset
    if task == "fold":
        cloth = add(
            world,
            "flexcomp",
            name="cloth",
            type="grid",
            count="7 7 1",
            spacing=".020 .020 .020",
            radius=".0025",
            dim="2",
            mass=".035",
            pos=f"{x} 0 .222",
            rgba=".91 .61 .48 1",
        )
        add(cloth, "edge", equality="true", damping=".02")
        add(
            cloth, "contact", selfcollide="auto", internal="true", friction="1 .01 .001"
        )
        # Small sewn grasp tabs share the corner vertex bodies.
        eq = add(root, "equality")
        for side, idx in zip(SIDES, (6, 0)):
            add(
                eq,
                "connect",
                name="pinch_" + side,
                body1="cloth_" + str(idx),
                body2="openarmx_" + side + "_link7",
                anchor="0 0 0",
                active="false",
                solref=".009 1",
            )
        spec = mj.MjSpec.from_string(ET.tostring(root, encoding="unicode"))
        for idx in (0, 6):
            spec.body(f"cloth_{idx}").add_geom(
                name=f"tab{idx}",
                type=mj.mjtGeom.mjGEOM_BOX,
                size=[0.009, 0.010, 0.008],
                rgba=[0.1, 0.1, 0.1, 1],
                mass=0.001,
                friction=[1.5, 0.03, 0.001],
            )
        return spec.compile()
    if task in ("drawer", "handoff_store"):
        drawer = add(world, "body", name="drawer", pos=f"{x + 0.09} 0 .227")
        add(
            drawer,
            "joint",
            name="rail",
            type="slide",
            axis="-1 0 0",
            range="0 .12",
            damping=".35",
        )

        def tray(name, pos, size):
            add(
                drawer,
                "geom",
                name=name,
                type="box",
                pos=pos,
                size=size,
                mass=".045",
                rgba=".23 .72 .66 1",
            )

        tray("floor", "0 0 0", ".068 .098 .004")
        for sign in (-1, 1):
            tray("wall" + str(sign), f"0 {sign * 0.095} .016", ".068 .003 .016")
            tray("end" + str(sign), f"{sign * 0.065} 0 .012", ".003 .095 .012")
        tray("handle", "-.088 .070 .018", ".017 .009 .009")
        loc = (x, -0.16, 0.228)
        size = ".014 .012 .016"
    if task != "drawer":
        loc = (x, 0.135, 0.228)
        size = ".051 .014 .016"
    obj = add(world, "body", name="payload", pos=" ".join(map(str, loc)))
    add(obj, "freejoint", name="payload_free")
    add(
        obj,
        "geom",
        name="block",
        type="box",
        size=size,
        mass=".030",
        friction="1.4 .03 .001",
        rgba=".96 .38 .46 1",
    )
    return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
