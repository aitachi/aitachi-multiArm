import tempfile
import unittest
from pathlib import Path

from openarmx_project.harness.loop import execute
from openarmx_project.harness.memory import Memory
from openarmx_project.harness.prompt import next_prompt
from openarmx_project.harness.router import route
from openarmx_project.harness.skills import SKILLS


def success(request):
    return dict(task=request["skill"], seed=request["seed"], success=1,
                paired_commands=2, feedback=2)


class HarnessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "memory.sqlite"
        self.memory = Memory(self.path)
        self.addCleanup(self.memory.db.close)

    def test_route(self):
        self.assertEqual(route("先折毛巾，再双臂交接"), ["fold", "handoff"])
        self.assertEqual(route("drawer then hand off the block"), ["drawer", "handoff"])
        with self.assertRaises(ValueError):
            route("drawer then do not fold")

    def test_skill_prompt(self):
        for skill in SKILLS.values():
            self.assertEqual(route(skill.policy_prompt), [skill.name])
        ctx = dict(instruction="fold then drawer", completed=[{"task": "fold"}],
                   seed=7, plan=["fold", "drawer"])
        prompt = next_prompt(ctx)
        self.assertEqual((prompt["step"], prompt["completed"], prompt["policy_prompt"]),
                         (2, ["fold"], SKILLS["drawer"].policy_prompt))

    def test_resume(self):
        execute(self.memory, "job", "fold then drawer", 7, success, 1)
        second = Memory(self.path)
        self.addCleanup(second.db.close)
        calls = []
        def record(request):
            calls.append(request["skill"])
            return success(request)
        execute(second, "job", None, None, record)
        execute(second, "job", None, None, record)
        self.assertEqual(calls, ["drawer"])
        with self.assertRaises(ValueError):
            execute(second, "job", "drawer", None, record)

    def test_failed_step_retries(self):
        def fail(request):
            return dict(success(request), feedback=0)
        with self.assertRaises(RuntimeError):
            execute(self.memory, "job", "fold", None, fail)
        result = execute(self.memory, "job", None, None, success)
        self.assertEqual(len(result["completed"]), 1)
