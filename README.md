# wrong-target-block-rate-gate

A tiny, shell‑only Python utility that analyses UI‑automation event logs and reports how often identity checks block inline actions that were aimed at the wrong row. It distinguishes those blocked actions from false passes and decides, via a simple rate gate, whether the underlying element‑reference binding should be fixed instead of adding more validation checks.

## Where the idea comes from

During regression testing of a browser‑based worker, three distinct failure shapes were kept separate on purpose:

1. **False passes** – the worst kind, where a broken binding is reported as successful.  
2. **Wrong‑target actions that slipped through** – the identity check missed the mistake.  
3. **Wrong‑target actions that the identity check blocked** – these appear as successes in a naïve pass‑rate metric, masking the underlying problem.

Because the blocked actions looked like successes, a hard rule was introduced: if the share of blocked inline actions exceeds a tenth of all inline actions, **or** if the same task experiences repeated blocks, stop adding more validation and fix the reference binding itself.

## Design notes

* **Pure core** - all logic lives in `src/core.py` as pure functions;
  `src/cli.py` only parses arguments, reads the JSON file, and sets exit
  codes.
* Each event is a dict: `task_id`, `action_kind` (`inline` or `other`),
  `outcome` - one of `ok`, `false_pass`, `wrong_target`,
  `wrong_target_blocked`, `step_truncated`, `budget_stop`,
  `planner_error`.
* The denominator is inline actions only; `other` actions never enter the
  rate. Blocked events are counted separately and never merged into
  `false_pass` or `ok`.
* `evaluate_gate(events, rate_threshold=0.10, same_task_threshold=2)`
  returns `verdict`, `inline_total`, `blocked`, `blocked_rate`,
  `false_pass`, `worst_task`, `worst_task_blocked`, `counts`, `flags`,
  `reasons`. The rate trips only when strictly greater than the threshold;
  exactly at the threshold does not trip.
* Verdicts: `ok`, `fix_ref_binding` (rate exceeded or same-task repeat),
  `false_pass_present` (outranks everything), `inconclusive` (no inline
  actions).
* Shell only: it runs no browser and collects no events itself. It is the
  downstream metric companion to identity-bound element refs - those bind
  the ref, this gate measures how often the binding still had to save you.

## Usage

```bash
# Example events.json
cat > events.json <<'EOF'
[
  {"task_id": "task-a", "action_kind": "inline", "outcome": "ok"},
  {"task_id": "task-b", "action_kind": "inline", "outcome": "wrong_target_blocked"},
  {"task_id": "task-b", "action_kind": "inline", "outcome": "wrong_target_blocked"}
]
EOF

python3 src/cli.py --input events.json --json
```

Optional flags: `--rate-threshold` (default 0.10) and
`--same-task-threshold` (default 2). The JSON output carries the verdict,
counts, blocked rate, worst task, flags, and reasons.

Exit codes convey the verdict for easy scripting:

| Exit code | Verdict                |
|-----------|------------------------|
| 0         | `ok`                   |
| 1         | `fix_ref_binding`      |
| 2         | `false_pass_present` or `inconclusive` |

## Tests

The project ships a standard unittest suite. Run it with:

```bash
python3 -m unittest discover -s test -v
```

All tests should pass on Python 3.8+ using only the standard library.

## License

This software is released under the MIT License. See the LICENSE file for the full text. 

