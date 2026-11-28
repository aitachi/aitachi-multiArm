"""Serialize a joint trajectory for review against the V10 7-DoF config.

This module builds messages. It has no ROS publisher and requires limits
provided by the local robot integrator. Grippers have separate controllers.
"""
from math import isfinite
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


def build(arm, positions, start, joint_limits, max_speed, seconds):
    if arm not in ("left", "right"):
        raise ValueError("expected left or right")
    if any(len(x) != 7 for x in (positions, start, joint_limits, max_speed)):
        raise ValueError("V10 per-arm trajectory requires seven joint coordinates")
    if not isfinite(seconds) or not 0.05 <= seconds <= 120:
        raise ValueError("duration outside supported range")
    for p, q, limits, speed in zip(positions, start, joint_limits, max_speed):
        low, high = limits
        if not all(map(isfinite, (p, q, low, high, speed))) or not (
            low <= p <= high and low <= q <= high and 0 < speed and abs(p-q) <= speed*seconds
        ):
            raise ValueError("joint bounds or velocity exceeded")
    message = JointTrajectory()
    message.joint_names = [f"openarmx_{arm}_joint{i}" for i in range(1, 8)]
    point = JointTrajectoryPoint()
    point.positions = list(positions)
    ns = round(seconds * 1e9)
    point.time_from_start.sec, point.time_from_start.nanosec = divmod(ns, 10**9)
    message.points = [point]
    return message
