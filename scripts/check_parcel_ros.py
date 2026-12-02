"""Run DDS round trips against a separately started parcel Harness node."""
import json

import rclpy
from openarmx_parcel_interfaces.srv import CheckParcel, PlanParcel
from openarmx_project.harness.parcel import TASKS


def run(client):
    plan = client.create_client(PlanParcel, "parcel/plan")
    check = client.create_client(CheckParcel, "parcel/check")
    rows = []

    def call(service, request):
        if not service.wait_for_service(timeout_sec=5):
            raise RuntimeError(f"Unavailable service {service.srv_name}")
        future = service.call_async(request)
        rclpy.spin_until_future_complete(client, future, timeout_sec=5)
        if not future.done():
            raise TimeoutError(service.srv_name)
        return future.result()

    def record(task, case, passed):
        if not passed:
            raise RuntimeError(f"DDS response mismatch: {task} {case}")
        rows.append({"task": task, "case": case})

    for key, task in TASKS.items():
        reply = call(plan, PlanParcel.Request(instruction=task.title))
        record(key, "plan", reply.accepted and reply.tools == [key]
               and reply.policy_prompts == [task.prompt] and reply.confirmation_keys == [task.confirmation])
        good = dict(tool=key, location=task.source, pose_valid=True, target_clear=True,
                    grip_confirmed=True, released=True, observed_at=task.target,
                    confirmation_key=task.confirmation, station_confirmed=True)
        for field, change, action in [
                ("complete", {}, "complete"), ("source", {"location":"other"}, "clarify_source"),
                ("localize", {"pose_valid":False}, "relocalize"),
                ("destination", {"target_clear":False}, "wait_for_clearance"),
                ("grasp", {"grip_confirmed":False}, "reacquire"),
                ("release", {"released":False}, "inspect_placement"),
                ("placement", {"observed_at":"other"}, "inspect_placement"),
                ("station", {"station_confirmed":False}, "inspect_station")]:
            reply = call(check, CheckParcel.Request(**(good | change)))
            record(key, field, reply.valid_request and reply.success == (action == "complete")
                   and reply.action == action and json.loads(reply.memory_json)["task"] == key
                   and len(reply.stages) == len(reply.passed) and reply.passed[-1] == reply.success)
        reply = call(check, CheckParcel.Request(**(good | {"confirmation_key":"wrong"})))
        record(key, "wrong_confirmation_key", not reply.valid_request and bool(reply.error))
    keys = ["induct", "singulate", "present_label", "weigh", "measure", "express"]
    reply = call(plan, PlanParcel.Request(instruction=" then ".join(keys)))
    record("sequence", "six_stages", reply.accepted and reply.tools == keys)
    reply = call(plan, PlanParcel.Request(instruction="取消出库集包"))
    record("sequence", "cancel", not reply.accepted and bool(reply.error))
    reply = call(check, CheckParcel.Request(tool="unknown"))
    record("unknown", "invalid_tool", not reply.valid_request and bool(reply.error))
    return rows


if __name__ == "__main__":
    rclpy.init()
    node = rclpy.create_node("parcel_probe", namespace="jobs_tabletop_sim")
    try:
        results = run(node)
        print(json.dumps(dict(ros_distro="humble", passed=len(results), cases=results), indent=2))
    finally:
        node.destroy_node()
        rclpy.shutdown()
