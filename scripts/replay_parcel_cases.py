"""Replay labelled synthetic evidence and record the actual tool responses."""
import json
from pathlib import Path

from openarmx_project.harness.parcel import TASKS
from openarmx_project.harness.parcel.__main__ import replay
from openarmx_project.harness.router import route

CASES = Path(__file__).resolve().parents[1] / "tests" / "parcel_cases.jsonl"


def audit():
    for line in CASES.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        task = TASKS[row["task"]]
        good = dict(location=task.source, pose_valid=True, target_clear=True, grip_confirmed=True,
                    released=True, observed_at=task.target, **{task.confirmation:True})
        changes = {"source": ("location","other","clarify_source"),
                   "localize": ("pose_valid",False,"relocalize"),
                   "destination": ("target_clear",False,"wait_for_clearance"),
                   "grasp": ("grip_confirmed",False,"reacquire"),
                   "release": ("released",False,"inspect_placement"),
                   "placement": ("observed_at","other","inspect_placement"),
                   "station": (task.confirmation,False,"inspect_station")}
        for fault, (field, value, recovery) in changes.items():
            for index, description in enumerate(row["faults"][fault]):
                bad = dict(good, **{field:value})
                if fault in {"source", "localize", "destination", "grasp", "release"}:
                    bad.update(released=False, observed_at=bad["location"])
                if fault in {"source", "localize", "destination"}:
                    bad["grip_confirmed"] = False
                bad[task.confirmation] = False
                attempts = [bad, good] if index == 0 else [bad]*3
                actual = replay(task.key, [attempts])
                actions = [event["action"] for event in actual["events"]]
                expected = [recovery, "complete"] if index == 0 else [recovery]*3
                yield dict(tool=task.key, fault=fault, synthetic=True, description=description,
                           generation_id=row["request_id"], observations=attempts, actual=actual,
                           passed=actions == expected and actual["success"] == (index == 0))
        for instruction in row["reject"]:
            try:
                selected = route(instruction, domain="parcel")
            except ValueError:
                selected = []
            yield dict(tool=task.key, synthetic=True, generation_id=row["request_id"],
                       instruction=instruction, expected="reject", selected=selected, passed=not selected)


if __name__ == "__main__":
    rows = list(audit())
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
    raise SystemExit(int(any(not row["passed"] for row in rows)))
