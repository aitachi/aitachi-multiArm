"""ROS 2 Humble integration for the MuJoCo fixture, under /jobs_sim only."""
import argparse
import json
import time

import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from manipulation_lab.env import Fixture, SCALE, features
from manipulation_lab.policy import ActionChunk

JOINTS = ["left_pad_slider", "right_pad_slider"]


class Simulation(Node):
    def __init__(self, seed):
        super().__init__("fixture", namespace="jobs_sim")
        self.env = Fixture("bimanual")
        self.obs = self.env.reset(seed)
        self.feedback = self.create_publisher(JointState, "joint_states", 10)
        self.subscription = self.create_subscription(JointTrajectory, "command", self.act, 10)
        self.accepted = 0
        self.done = False
        self.info = {}

    def act(self, msg):
        if self.done or msg.joint_names != JOINTS or len(msg.points) != 1:
            return
        pos = np.asarray(msg.points[0].positions)
        if pos.shape != (2,) or not np.isfinite(pos).all() or np.any(np.abs(pos) > SCALE + 1e-8):
            return
        self.obs, _, success, timeout, self.info = self.env.step(pos / SCALE)
        self.done = success or timeout
        sample = JointState()
        sample.header.stamp = self.get_clock().now().to_msg()
        sample.name = JOINTS
        sample.position = self.env.data.qpos[:2].tolist()
        sample.velocity = self.env.data.qvel[:2].tolist()
        self.feedback.publish(sample)
        self.accepted += 1


class PolicyNode(Node):
    def __init__(self, weights):
        super().__init__("chunk_policy", namespace="jobs_sim")
        self.pub = self.create_publisher(JointTrajectory, "command", 10)
        self.sub = self.create_subscription(JointState, "joint_states", self.read, 10)
        self.received = 0
        self.policy = ActionChunk()
        with np.load(weights) as artifact:
            for name in artifact.files:
                setattr(self.policy, name, artifact[name])

    def read(self, msg):
        if msg.name == JOINTS:
            self.received += 1

    def send(self, obs):
        msg = JointTrajectory()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.joint_names = JOINTS
        point = JointTrajectoryPoint()
        point.positions = (self.policy.predict(features(obs))[0] * SCALE).tolist()
        point.time_from_start.nanosec = 24_000_000
        msg.points = [point]
        self.pub.publish(msg)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--weights", default="results/bimanual/mini_vla.npz")
    p.add_argument("--seed", type=int, default=900001)
    args = p.parse_args()
    rclpy.init()
    sim, controller = Simulation(args.seed), PolicyNode(args.weights)
    try:
        deadline = time.monotonic() + 5
        while not controller.pub.get_subscription_count() or not sim.feedback.get_subscription_count():
            if time.monotonic() > deadline:
                raise RuntimeError("ROS 2 discovery timed out")
            rclpy.spin_once(sim, timeout_sec=.05)
            rclpy.spin_once(controller, timeout_sec=.05)
        while not sim.done:
            before = sim.accepted
            controller.send(sim.obs)
            rclpy.spin_once(sim, timeout_sec=1.)
            rclpy.spin_once(controller, timeout_sec=1.)
            if sim.accepted != before + 1 or controller.received != sim.accepted:
                raise RuntimeError("ROS 2 message trace lost or out of sync")
        print(json.dumps(dict(task=sim.env.task.name, commands=sim.accepted,
                              feedback=controller.received, **sim.info)))
    finally:
        controller.destroy_node()
        sim.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
