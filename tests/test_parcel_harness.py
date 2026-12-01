import json
import unittest
from collections import Counter
from unittest.mock import Mock, patch

from openarmx_project.harness.parcel import (
    ROOT, SCENARIOS, TASKS, index, infer_actions, invoke, tool_schemas,
)
from openarmx_project.harness.parcel.__main__ import replay
from openarmx_project.harness.router import route


def observed(key, **changes):
    task = TASKS[key]
    return dict(dict(location=task.source, pose_valid=True, target_clear=True,
                     grip_confirmed=True, released=True, observed_at=task.target, **{task.confirmation: True}), **changes)


class ParcelTests(unittest.TestCase):
    def test_catalog_tools_skills_and_corpus(self):
        self.assertEqual(len(TASKS), 13)
        self.assertEqual(set(TASKS), {s["function"]["name"] for s in tool_schemas()})
        indexed = {(key, row["instruction"]) for key, _, _, row in index()}
        for key in TASKS:
            with self.subTest(key=key):
                slug = "parcel-" + key.replace("_", "-")
                self.assertIn(f"name: {slug}", (ROOT/"skills"/slug/"SKILL.md").read_text(encoding="utf-8"))
                rows = [json.loads(line) for line in (ROOT/"memory"/f"{key}.jsonl")
                        .read_text(encoding="utf-8").splitlines()]
                self.assertEqual(Counter(r["scenario"] for r in rows), {s: 20 for s in SCENARIOS})
                self.assertEqual(len({r["instruction"] for r in rows}), 100)
                for i, row in enumerate(rows):
                    self.assertEqual(row["task"], key)
                    self.assertTrue(row["synthetic"] and row["check"] and row["model"] and row["request_id"])
                    self.assertEqual((key, row["instruction"]) in indexed, i % 5 != 4)

    def test_each_tool_and_failure_boundary(self):
        for key, task in TASKS.items():
            with self.subTest(key=key):
                self.assertEqual(route("请把纸盒移至"+task.target, domain="parcel"), [key])
                self.assertTrue(invoke(key, observed(key))["success"])
                for field, value, action, scenario in [
                        (task.confirmation, False, "inspect_station", SCENARIOS[4]),
                        ("location", "wrong", "clarify_source", SCENARIOS[1]),
                        ("pose_valid", False, "relocalize", SCENARIOS[1]),
                        ("target_clear", False, "wait_for_clearance", SCENARIOS[3]),
                        ("grip_confirmed", False, "reacquire", SCENARIOS[2]),
                        ("released", False, "inspect_placement", SCENARIOS[4]),
                        ("observed_at", "elsewhere", "inspect_placement", SCENARIOS[4])]:
                    row = invoke(key, observed(key, **{field:value}))
                    self.assertFalse(row["success"])
                    self.assertEqual((row["action"], row["memory"]["scenario"]), (action, scenario))
                    self.assertEqual(row["memory"]["task"], key)

    def test_invalid_and_ambiguous(self):
        for phrase in ("关闭电灯", "不要上秤", "小件筐或大件筐", "", "skip express"):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                route(phrase, domain="parcel")
        with self.assertRaises(ValueError):
            invoke("weigh", observed("weigh", pose_valid="true"))

    def test_retry_and_continuity(self):
        first = [observed("induct", grip_confirmed=False), observed("induct")]
        result = replay("入站上料，然后上秤", [first, [observed("weigh")]])
        self.assertEqual([r["action"] for r in result["events"]], ["reacquire","complete","complete"])
        bad = [observed("induct", pose_valid=False)]
        self.assertFalse(replay("入站上料，然后上秤", [bad*3, [observed("weigh")]])["success"])
        for plan, attempts in [("induct", [bad*4]), ("induct", [first*2]),
                               ("weigh then dispatch", [[observed("weigh")], [observed("dispatch")]])]:
            with self.assertRaises(ValueError):
                replay(plan, attempts)

    def test_six_stage_inspection_sort(self):
        keys = ["induct", "singulate", "present_label", "weigh", "measure", "express"]
        attempts = [[observed(key, location=TASKS[keys[i-1]].target)] if i else [observed(key)]
                    for i, key in enumerate(keys)]
        self.assertTrue(replay(" then ".join(keys), attempts)["success"])
        attempts[-1][0]["location"] = "分拣台"
        with self.assertRaises(ValueError):
            replay(" then ".join(keys), attempts)

    def test_policy_interface(self):
        policy = Mock()
        policy.infer.return_value = {"actions": [[0.1]]}
        for key, task in TASKS.items():
            observation = {"state": [1], "prompt": "old"}
            self.assertEqual(infer_actions(key, observation, policy), [[0.1]])
            policy.infer.assert_called_with({"state": [1], "prompt": task.prompt})
            self.assertEqual(observation["prompt"], "old")

    def test_generated_fault_recovery_and_rejections(self):
        from scripts.replay_parcel_cases import audit
        records = list(audit())
        self.assertEqual(len(records), 13 * (14 + 3))
        failures = [r.get("instruction", r.get("description")) for r in records if not r["passed"]]
        self.assertEqual(failures, [])

    def test_network_fallback_is_opt_in(self):
        with patch("openarmx_project.harness.parcel.qwen.classify", return_value="dispatch") as classifier:
            with self.assertRaises(ValueError):
                route("xyz", domain="parcel")
            self.assertEqual(route("xyz", domain="parcel-qwen"), ["dispatch"])
            with self.assertRaises(ValueError):
                route("取消出库集包", domain="parcel-qwen")
            classifier.assert_called_once_with("xyz")
