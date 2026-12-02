"""ROS 2 Humble services for the parcel planning and observation contracts."""
import json

import rclpy
from rclpy.node import Node
from openarmx_parcel_interfaces.srv import CheckParcel, PlanParcel

from . import FIELDS, TASKS, invoke
from .__main__ import plan_carton


class ParcelNode(Node):
    def __init__(self):
        super().__init__("parcel_harness", namespace="jobs_tabletop_sim")
        self.create_service(PlanParcel, "parcel/plan", self.plan)
        self.create_service(CheckParcel, "parcel/check", self.check)

    def plan(self, request, response):
        try:
            keys = plan_carton(request.instruction)
        except ValueError as exc:
            response.error = str(exc)
            return response
        response.tools = keys
        response.policy_prompts = [TASKS[key].prompt for key in keys]
        response.confirmation_keys = [TASKS[key].confirmation for key in keys]
        response.accepted = True
        return response

    def check(self, request, response):
        task = TASKS.get(request.tool)
        if task is None or request.confirmation_key != task.confirmation:
            response.error = "Unknown tool or incorrect station confirmation key"
            return response
        observation = {key: getattr(request, key) for key in FIELDS}
        observation[task.confirmation] = request.station_confirmed
        result = invoke(task.key, observation)
        response.valid_request = True
        response.success = result["success"]
        response.action = result["action"]
        response.stages = [stage["stage"] for stage in result["trace"]]
        response.passed = [stage["passed"] for stage in result["trace"]]
        response.memory_json = json.dumps(result["memory"], ensure_ascii=False)
        return response


def main():
    rclpy.init()
    node = ParcelNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
