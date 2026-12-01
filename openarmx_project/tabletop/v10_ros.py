"""Exercise the OpenArmX V10 forward-position topic contract in MuJoCo."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import rclpy
import yaml
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray

from .language import COMMANDS, plan
from .run import episode

CONFIG_SHA256 = "3bbe9a70323744991262fe14970388b977a6f0cc582542c296f3db703c71d16f"


def read_groups(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONFIG_SHA256:
        raise ValueError("Expected the pinned V10 bimanual controller configuration")
    config = yaml.safe_load(raw)
    return {
        side: config[f"{side}_forward_position_controller"]["ros__parameters"]["joints"]
        for side in ("left", "right")
    }


class ForwardPositionBridge:
    def __init__(self, policy, servo, groups):
        self.policy, self.servo, self.groups = policy, servo, groups
        self.publishers = {}
        self.pending = {}
        self.feedback = None
        self.count = 0
        self.sent = self.received_states = 0
        for side in groups:
            topic = f"{side}_forward_position_controller/commands"
            self.publishers[side] = policy.create_publisher(Float64MultiArray, topic, 10)
            servo.create_subscription(Float64MultiArray, topic,
                                      lambda msg, side=side: self.receive(side, msg), 10)
        self.states = servo.create_publisher(JointState, "joint_states", 10)
        policy.create_subscription(JointState, "joint_states", self.read_state, 10)
        self.wait(lambda: all(p.get_subscription_count() == 1
                              for p in [self.states, *self.publishers.values()]))

    def wait(self, ready):
        deadline = time.monotonic() + 5
        while not ready():
            if time.monotonic() >= deadline:
                raise TimeoutError("V10 simulation DDS discovery or exchange timed out")
            rclpy.spin_once(self.servo, timeout_sec=0.001)
            rclpy.spin_once(self.policy, timeout_sec=0.001)

    def receive(self, side, msg):
        values = np.asarray(msg.data)
        if side in self.pending or values.shape != (8,) or not np.isfinite(values).all():
            raise ValueError(f"Invalid {side} position command")
        self.pending[side] = values

    def read_state(self, msg):
        self.feedback = msg
        self.received_states += 1

    def __call__(self, model, data, command):
        ids = model.actuator_trnid[:, 0]
        names = [model.joint(i).name for i in ids]
        targets = dict(zip(names, command))
        self.pending.clear()
        for side, joints in self.groups.items():
            if targets[joints[-1]] != targets[f"openarmx_{side}_finger_joint2"]:
                raise ValueError("V10 requires a symmetric gripper target")
            self.publishers[side].publish(Float64MultiArray(data=[targets[j] for j in joints]))
        self.sent += 1
        self.wait(lambda: len(self.pending) == 2)
        decoded = {}
        for side, values in self.pending.items():
            decoded.update(zip(self.groups[side], values))
            decoded[f"openarmx_{side}_finger_joint2"] = values[-1]
        q = np.array([decoded[name] for name in names])
        limits = model.jnt_range[ids]
        if np.any(q < limits[:, 0] - 1e-7) or np.any(q > limits[:, 1] + 1e-7):
            raise ValueError("Command exceeds simulated joint limits")
        state = JointState(name=names, position=data.qpos[model.jnt_qposadr[ids]].tolist())
        state.header.stamp = self.servo.get_clock().now().to_msg()
        self.feedback = None
        self.states.publish(state)
        self.wait(lambda: self.feedback is not None)
        if self.feedback != state:
            raise ValueError("Joint state feedback mismatch")
        self.count += 1
        return q


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("controller_yaml", type=Path)
    groups = read_groups(parser.parse_args().controller_yaml)
    rclpy.init()
    policy = Node("task_policy", namespace="jobs_tabletop_sim")
    servo = Node("v10_mujoco_servo", namespace="jobs_tabletop_sim")
    try:
        bridge = ForwardPositionBridge(policy, servo, groups)
        with np.load("results/tabletop/cartesian_bc.npz") as saved:
            weights = saved["weights"]
        for word, task in COMMANDS.items():
            before = bridge.count
            row = episode(task, 910, camera=True, planner=lambda x: plan(weights, word, x),
                          transport=bridge)
            cycles = bridge.count - before
            print(json.dumps(dict(**row, paired_commands=cycles, feedback=cycles),
                             ensure_ascii=False), flush=True)
            if not row["success"] or cycles == 0:
                raise RuntimeError(f"{task} failed")
    finally:
        policy.destroy_node()
        servo.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
