"""Each case is independently named in unittest output."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from openarmx_project.harness import router
from openarmx_project.harness.faults import classify
from openarmx_project.harness.loop import accepted, execute
from openarmx_project.harness.memory import Memory
from openarmx_project.harness.prompt import next_prompt
from openarmx_project.harness.retrieval import examples
from openarmx_project.harness.skills import RECIPES, SKILLS
from openarmx_project.harness.supervisor import monitor, Supervisor
from openarmx_project.harness.tools import STAGE_TOOLS
from openarmx_project.tabletop.language import plan
from openarmx_project.tabletop.run import script


class Matrix(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "memory.db"
        self.memory = Memory(self.path)
        self.addCleanup(self.memory.db.close)

    def skill(self, key):
        prompt = SKILLS[key].policy_prompt
        request = next_prompt(dict(plan=[key], instruction=prompt, seed=910, completed=[]))
        self.assertEqual(router.route(prompt), [key])
        self.assertEqual(request["tools"], [s[0] for s in script(key, .22)[1]])
        self.assertTrue(any(r["id"] == request["memory_id"] and r["skill"] == key for r, _, _ in examples()))
        with np.load("results/tabletop/cartesian_bc.npz") as saved:
            weights = saved["weights"]
        for x in (.21, .22, .23):
            expected = plan(weights, prompt, x)
            self.assertEqual(len(expected), len(RECIPES[key]))
            for i, name in enumerate(RECIPES[key]):
                pair, stop = STAGE_TOOLS[name](request, i, x, weights)
                np.testing.assert_allclose(pair, expected[i])
                self.assertEqual(stop, i + 1 == len(expected))

    def invalid_output(self, kind):
        request = dict(skill="drawer", policy_prompt=SKILLS["drawer"].policy_prompt)
        with np.load("results/tabletop/cartesian_bc.npz") as saved:
            weights = saved["weights"].copy()
        if kind == "order":
            with self.assertRaises(ValueError):
                STAGE_TOOLS["clear"](request, 0, .22, weights)
        else:
            weights[0, 0] = float(kind)
            with self.assertRaises(ValueError):
                STAGE_TOOLS["approach"](request, 0, .22, weights)

    def negative(self, text):
        with self.assertRaises(ValueError):
            router.route(text)

    def sequence(self, value):
        text, expected = value
        self.assertEqual(router.route(text), expected)

    def failure(self, value):
        code, message = value
        with self.assertRaisesRegex((TimeoutError, RuntimeError), message):
            monitor([sys.executable, "-c", code], {}, .6, .22)

    def recovery(self, reason):
        sup = Supervisor(self.path, "demo", self.path, 3, 2, 1)
        self.addCleanup(sup.db.close)
        row = dict(task="fold", seed=910, paired_commands=10, feedback=10, success=1)
        req = dict(skill="fold", seed=910, step=1)
        with patch("openarmx_project.harness.supervisor.monitor", side_effect=[RuntimeError(reason), row]) as worker:
            self.assertEqual(sup(req), row)
            self.assertEqual(sup(req), row)
            self.assertEqual(worker.call_count, 2)
        states = list(sup.db.execute("SELECT status FROM attempts ORDER BY number"))
        self.assertEqual(states, [(classify(reason),), ("accepted",)])

    def check(self, changes):
        row = dict(task="drawer", seed=1, success=1, paired_commands=5, feedback=5)
        row.update(changes)
        self.assertFalse(accepted(dict(skill="drawer", seed=1), row))

    def restart(self, key):
        def run(req):
            return dict(task=req["skill"], seed=req["seed"], success=1, paired_commands=5, feedback=5)
        execute(self.memory, "run", key+" then "+key, 1, run, 1)
        reopened = Memory(self.path)
        self.addCleanup(reopened.db.close)
        ctx = execute(reopened, "run", None, None, run)
        self.assertEqual([r["task"] for r in ctx["completed"]], [key,key])

    def stale(self, situation):
        sup = Supervisor(self.path, "demo", self.path, 2, 2, 1)
        self.addCleanup(sup.db.close)
        req = dict(skill="fold", seed=910, step=1)
        row = dict(task="fold", seed=910, paired_commands=1, feedback=1, success=1)
        if situation == "interrupted":
            with sup.db:
                sup.db.execute("INSERT INTO attempts VALUES ('demo',1,1,'running','',0,NULL)")
            with patch("openarmx_project.harness.supervisor.monitor", return_value=row):
                self.assertEqual(sup(req), row)
            self.assertEqual(sup.db.execute("SELECT status FROM attempts WHERE number=1").fetchone()[0], "interrupted")
        else:
            error = "FileNotFoundError" if situation == "configuration" else "DDS deadline"
            with patch("openarmx_project.harness.supervisor.monitor", side_effect=RuntimeError(error)) as worker:
                with self.assertRaises(RuntimeError):
                    sup(req)
                self.assertEqual(worker.call_count, 1 if situation == "configuration" else 2)


CASES = {
    "skill": list(SKILLS),
    "invalid_output": ["nan", "inf", "order"],
    "negative": ["不要折毛巾", "跳过抽屉收纳", "关闭电灯", "drawer then do not fold"],
    "sequence": [("fold then fold", ["fold","fold"]), ("先抽屉收纳，再双臂交接", ["drawer","handoff"]),
                 ("handoff；fold；drawer", ["handoff","fold","drawer"])],
    "failure": [("import time;time.sleep(4)", "no inference"),
                ("import os;os.abort()", "worker exited"),
                ("import time\nwhile True: print('{\u0022progress\u0022:1}',flush=True);time.sleep(.03)", "total execution")],
    "recovery": ["worker exited -9", "no inference or DDS progress", "task acceptance failed"],
    "check": [dict(seed=2), dict(task="fold"), dict(success=0), dict(feedback=4), dict(paired_commands=0)],
    "restart": list(SKILLS),
    "stale": ["interrupted", "configuration", "exhausted"],
}
for method, cases in CASES.items():
    for index, case in enumerate(cases, 1):
        def test(self, method=method, case=case):
            getattr(self, method)(case)
        setattr(Matrix, f"test_{method}_{index}", test)


class TrackingTests(unittest.TestCase):
    def test_transient_resets(self):
        from openarmx_project.harness.tracking import TrackingGuard
        g = TrackingGuard()
        for t, e in [(0, 1), (.2, 0), (.3, 1), (.4, 1)]:
            g.observe(t, np.array([e]), np.zeros(1))
        self.assertEqual(g.peak, 1)

    def test_sustained_deviation(self):
        from openarmx_project.harness.tracking import TrackingGuard
        g = TrackingGuard()
        g.observe(0, np.ones(1), np.zeros(1))
        with self.assertRaisesRegex(RuntimeError, "tracking deviation"):
            g.observe(.25, np.ones(1), np.zeros(1))

    def test_nonfinite_feedback(self):
        from openarmx_project.harness.tracking import TrackingGuard
        with self.assertRaises(ValueError):
            TrackingGuard().observe(0, np.array([np.nan]), np.zeros(1))


class SemanticGuards(unittest.TestCase):
    def test_reverse_transfer(self):
        with self.assertRaises(ValueError):
            router.route("右手把方块递给左手")

    def test_unsupported_count(self):
        with self.assertRaises(ValueError):
            router.route("把毛巾对折两次")

    def test_ambiguous_tasks(self):
        with self.assertRaises(ValueError):
            router.route("把毛巾放入抽屉")
