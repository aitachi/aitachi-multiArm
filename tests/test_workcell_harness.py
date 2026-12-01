import sqlite3
import tempfile
import unittest
from pathlib import Path
import numpy as np

from openarmx_project.harness.experience import remember, recall
from openarmx_project.harness.memory import Memory
from openarmx_project.harness.router import route
from openarmx_project.harness.workcell import run


class ContinuousWorld(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        with np.load("results/tabletop/cartesian_bc.npz") as data:
            self.weights = data["weights"]

    def play(self, **kwargs):
        return run(910, self.weights, **kwargs)

    def test_repair_and_recall(self):
        db = Memory(self.path / "state.db").db
        self.addCleanup(db.close)
        self.assertIsNone(recall(db, "handoff_store"))
        result = self.play(miss=True)
        states = {r["stage"]: r for r in result["trace"]}
        self.assertTrue(states["receiver_probe"]["left"])
        self.assertFalse(states["receiver_probe"]["right"])
        self.assertTrue(states["receiver_realign_pinch"]["right"])
        remember(db, result)
        memory = recall(db, "handoff_store")
        self.assertEqual(memory["accepted_examples"], 1)
        self.assertEqual(self.play(experience=memory)["success"], 1)
        self.assertIsNone(recall(db, "fold"))

    def test_three_restart_boundaries(self):
        for stage in ("receiver_probe", "giver_release", "release"):
            with self.subTest(stage=stage):

                def stop(row):
                    if row["stage"] == stage:
                        raise InterruptedError

                directory = self.path / stage
                with self.assertRaises(InterruptedError):
                    self.play(miss=True, directory=directory, observer=stop)
                result = self.play(miss=True, directory=directory)
                self.assertTrue(result["success"])
                trace = result["trace"]
                index = result["tools"].index(stage)
                self.assertTrue(all(r["restored"] for r in trace[: index + 1]))
                self.assertFalse(any(r["restored"] for r in trace[index + 1 :]))

    def test_locks(self):
        memory = Memory(self.path / "state.db")
        self.addCleanup(memory.db.close)
        with memory.run_lock("job-a"), memory.run_lock("job-b"):
            with self.assertRaises(RuntimeError), memory.run_lock("job-a"):
                pass
        with memory.run_lock("job-a"):
            pass

    def test_supported_compound_phrases(self):
        for phrase in (
            "交接后入屉",
            "左手把方块递给右手，再把它放进抽屉",
            "hand off the block then put it in the drawer",
        ):
            self.assertEqual(route(phrase), ["handoff_store"])

    def test_reference_resolution(self):
        for left in ("左手把物块递给右手", "把方块递给右手", "双臂交接"):
            self.assertEqual(route(left + "，再把它放进抽屉"), ["handoff_store"])
        for text in ("把它放进抽屉", "递给另一只手", "fold then put it in the drawer"):
            with self.assertRaisesRegex(ValueError, "Clarify"):
                route(text)

    def test_receiver_slips_after_release(self):
        with self.assertRaisesRegex(RuntimeError, "lost payload"):
            self.play(fault="receiver_slip")

    def test_jammed_rail(self):
        with self.assertRaisesRegex(RuntimeError, "drawer opening"):
            self.play(fault="rail_jam")

    def test_nonfinite_policy(self):
        broken = self.weights.copy()
        broken[:] = np.nan
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            run(910, broken)

    def test_contact_contracts(self):
        from openarmx_project.harness.contracts import TRANSFER, RECEIVER_HOLDS
        for left, right, allowed in ((True,False,False),(False,True,False),(True,True,True)):
            observation=dict(object="payload",left=left,right=right)
            if allowed:
                TRANSFER.check(observation)
            else:
                with self.assertRaises(RuntimeError):
                    TRANSFER.check(observation)
        with self.assertRaises(ValueError):
            RECEIVER_HOLDS.check(dict(object="towel",right=True))
