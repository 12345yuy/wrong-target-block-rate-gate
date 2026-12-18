import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.core import evaluate_gate, summarize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ev(task, outcome, kind="inline"):
    return {"task_id": task, "action_kind": kind, "outcome": outcome}


def oks(n, task="task-a"):
    return [ev(task, "ok") for _ in range(n)]


class GateTests(unittest.TestCase):
    def test_all_ok(self):
        self.assertEqual(evaluate_gate(oks(10))["verdict"], "ok")

    def test_no_inline_inconclusive(self):
        r = evaluate_gate([ev("t", "ok", "other")])
        self.assertEqual(r["verdict"], "inconclusive")

    def test_empty_inconclusive(self):
        self.assertEqual(evaluate_gate([])["verdict"], "inconclusive")

    def test_denominator_excludes_other(self):
        events = oks(9) + [ev("task-b", "wrong_target_blocked")]
        events += [ev("task-c", "wrong_target_blocked", "other")] * 5
        r = evaluate_gate(events)
        self.assertEqual(r["inline_total"], 10)
        self.assertEqual(r["blocked"], 1)

    def test_rate_exactly_at_threshold_does_not_trip(self):
        r = evaluate_gate(oks(9) + [ev("task-b", "wrong_target_blocked")])
        self.assertEqual(r["blocked_rate"], 0.1)
        self.assertEqual(r["verdict"], "ok")

    def test_rate_above_threshold_trips(self):
        r = evaluate_gate(oks(8) + [ev("task-b", "wrong_target_blocked")])
        self.assertEqual(r["verdict"], "fix_ref_binding")
        self.assertIn("blocked_rate_exceeded", r["flags"])

    def test_same_task_repeat_trips_at_low_rate(self):
        events = oks(30) + [ev("task-b", "wrong_target_blocked")] * 2
        r = evaluate_gate(events)
        self.assertEqual(r["verdict"], "fix_ref_binding")
        self.assertIn("same_task_repeat", r["flags"])
        self.assertEqual(r["worst_task"], "task-b")

    def test_false_pass_outranks(self):
        events = oks(5) + [ev("task-b", "wrong_target_blocked"),
                           ev("task-c", "false_pass")]
        self.assertEqual(evaluate_gate(events)["verdict"], "false_pass_present")

    def test_blocked_not_merged_into_false_pass(self):
        r = evaluate_gate(oks(20) + [ev("task-b", "wrong_target_blocked")])
        self.assertEqual(r["false_pass"], 0)
        self.assertEqual(r["counts"]["wrong_target_blocked"], 1)

    def test_other_outcomes_counted(self):
        r = evaluate_gate(oks(5) + [ev("t", "budget_stop"),
                                     ev("t", "planner_error")])
        self.assertEqual(r["counts"]["budget_stop"], 1)
        self.assertEqual(r["verdict"], "ok")

    def test_custom_threshold(self):
        events = oks(9) + [ev("task-b", "wrong_target_blocked")]
        self.assertEqual(evaluate_gate(events, rate_threshold=0.05)["verdict"],
                         "fix_ref_binding")

    def test_summarize(self):
        self.assertIn("blocked=0/3", summarize(evaluate_gate(oks(3))))


class CliTests(unittest.TestCase):
    def run_cli(self, events):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as fh:
            json.dump(events, fh)
            path = fh.name
        try:
            return subprocess.run(
                [sys.executable, os.path.join(ROOT, "src/cli.py"),
                 "--input", path, "--json"], capture_output=True, text=True)
        finally:
            os.unlink(path)

    def test_cli_ok(self):
        p = self.run_cli(oks(10))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["verdict"], "ok")

    def test_cli_fix_ref_binding(self):
        p = self.run_cli(oks(2) + [ev("task-b", "wrong_target_blocked")])
        self.assertEqual(p.returncode, 1)

    def test_cli_false_pass(self):
        p = self.run_cli(oks(5) + [ev("task-b", "false_pass")])
        self.assertEqual(p.returncode, 2)

    def test_cli_inconclusive(self):
        p = self.run_cli([])
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
