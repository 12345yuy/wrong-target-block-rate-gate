"""Pure functions: wrong-target-blocked rate gate for UI automation.

Blocked wrong-target actions are counted separately from false passes.
Crossing the rate (or repeating on one task) means fix the element
reference binding instead of adding more checks.
"""
from collections import Counter

OUTCOMES = ("ok", "false_pass", "wrong_target", "wrong_target_blocked",
            "step_truncated", "budget_stop", "planner_error")


def evaluate_gate(events, rate_threshold=0.10, same_task_threshold=2):
    inline = [e for e in (events or []) if e.get("action_kind") == "inline"]
    counts = dict(Counter(e.get("outcome", "ok") for e in inline))
    blocked_events = [e for e in inline
                      if e.get("outcome") == "wrong_target_blocked"]
    blocked = len(blocked_events)
    false_pass = counts.get("false_pass", 0)
    per_task = Counter(e.get("task_id", "") for e in blocked_events)
    worst_task, worst_blocked = (None, 0)
    if per_task:
        worst_task, worst_blocked = max(per_task.items(), key=lambda kv: kv[1])
    total = len(inline)
    rate = round(blocked / total, 4) if total else 0.0
    flags, reasons = [], []
    if not total:
        flags.append("no_inline_events")
        verdict = "inconclusive"
        reasons.append("no inline actions; rate has no denominator")
    else:
        if false_pass:
            flags.append("false_pass_present")
        if rate > rate_threshold:
            flags.append("blocked_rate_exceeded")
        if worst_blocked >= same_task_threshold:
            flags.append("same_task_repeat")
        if "false_pass_present" in flags:
            verdict = "false_pass_present"
        elif flags:
            verdict = "fix_ref_binding"
        else:
            verdict = "ok"
        reasons.append(
            "blocked counted separately; never merged into false_pass or ok")
    return {"verdict": verdict, "inline_total": total, "blocked": blocked,
            "blocked_rate": rate, "false_pass": false_pass,
            "worst_task": worst_task, "worst_task_blocked": worst_blocked,
            "counts": counts, "flags": flags, "reasons": reasons}


def summarize(result):
    return "verdict={} blocked={}/{} rate={}".format(
        result.get("verdict"), result.get("blocked", 0),
        result.get("inline_total", 0), result.get("blocked_rate", 0.0))
