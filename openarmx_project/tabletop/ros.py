"""Local DDS command/feedback exchange on the V10 tabletop simulator servo loop."""

import json
import time
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint
from .run import episode


class Bridge:
    def __init__(self):
        self.policy = Node("task_policy", namespace="jobs_tabletop_sim")
        self.servo = Node("mujoco_servo", namespace="jobs_tabletop_sim")
        self.cmd = self.policy.create_publisher(JointTrajectory, "command", 10)
        self.fb = self.servo.create_publisher(JointState, "feedback", 10)
        self.servo.create_subscription(JointTrajectory, "command", self.accept, 10)
        self.policy.create_subscription(JointState, "feedback", self.read, 10)
        self.received = self.applied = 0
        self.roundtrip_ms = []
        start = time.monotonic()
        while not min(
            self.cmd.get_subscription_count(), self.fb.get_subscription_count()
        ):
            if time.monotonic() - start > 5:
                raise TimeoutError("DDS discovery")
            rclpy.spin_once(self.policy, timeout_sec=0.02)

    def accept(self, msg):
        if msg.joint_names != self.names or len(msg.points) != 1:
            raise ValueError("unexpected trajectory")
        duration = msg.points[0].time_from_start
        if msg.header.stamp != self.stamp or (duration.sec, duration.nanosec) != (0, 8_000_000):
            raise ValueError("unexpected timestamp or point duration")
        q = np.asarray(msg.points[0].positions)
        if (
            q.shape != (18,)
            or not np.isfinite(q).all()
            or np.any(q < self.limits[:, 0] - 1e-7)
            or np.any(q > self.limits[:, 1] + 1e-7)
        ):
            raise ValueError("joint limits")
        self.command = q
        sample = JointState()
        sample.header = msg.header
        sample.name = self.names
        sample.position = self.data.qpos[self.adr].tolist()
        self.fb.publish(sample)
        self.applied += 1

    def read(self, msg):
        if (
            msg.name != self.names
            or msg.header.stamp != self.stamp
            or len(msg.position) != 18
            or not np.isfinite(msg.position).all()
        ):
            raise ValueError("feedback mismatch")
        self.received += 1

    def __call__(self, m, d, q):
        ids = m.actuator_trnid[:, 0]
        self.names = [m.joint(i).name for i in ids]
        self.limits = m.jnt_range[ids]
        self.adr = m.jnt_qposadr[ids]
        self.data = d
        msg = JointTrajectory()
        msg.joint_names = self.names
        self.stamp = self.policy.get_clock().now().to_msg()
        msg.header.stamp = self.stamp
        point = JointTrajectoryPoint()
        point.positions = q.tolist()
        point.time_from_start.nanosec = 8_000_000
        msg.points = [point]
        n = self.received
        started_ns = time.monotonic_ns()
        self.cmd.publish(msg)
        until = time.monotonic() + 2
        while self.received == n:
            rclpy.spin_once(self.servo, timeout_sec=0.01)
            rclpy.spin_once(self.policy, timeout_sec=0.01)
            if time.monotonic() > until:
                raise TimeoutError("DDS command/feedback")
        self.roundtrip_ms.append((time.monotonic_ns() - started_ns) / 1e6)
        return self.command


def main():
    from .language import COMMANDS, plan

    rclpy.init()
    bridge = Bridge()
    weights = np.load("results/tabletop/cartesian_bc.npz")["weights"]
    try:
        for word, task in COMMANDS.items():
            before = bridge.received
            accepted_before = bridge.applied
            bridge.roundtrip_ms.clear()
            row = episode(
                task,
                910,
                camera=True,
                planner=lambda x: plan(weights, word, x),
                transport=bridge,
            )
            print(
                json.dumps(
                    dict(
                        **row,
                        commands=bridge.applied - accepted_before,
                        feedback=bridge.received - before,
                        software_rtt_p50_ms=float(np.percentile(bridge.roundtrip_ms, 50)),
                        software_rtt_p95_ms=float(np.percentile(bridge.roundtrip_ms, 95)),
                        software_rtt_max_ms=max(bridge.roundtrip_ms),
                        joints=len(bridge.names),
                    ),
                    ensure_ascii=False,
                ),
                flush=True,
            )
    finally:
        bridge.policy.destroy_node()
        bridge.servo.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
