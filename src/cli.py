#!/usr/bin/env python3
"""CLI wrapper. IO only; logic lives in src/core.py."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.core import evaluate_gate, summarize  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True,
                        help="JSON list of event dicts")
    parser.add_argument("--rate-threshold", type=float, default=0.10)
    parser.add_argument("--same-task-threshold", type=int, default=2)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    with open(args.input, encoding="utf-8") as fh:
        events = json.load(fh)
    result = evaluate_gate(events, args.rate_threshold,
                           args.same_task_threshold)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(summarize(result))
        for reason in result["reasons"]:
            print(reason)
    return {"ok": 0, "fix_ref_binding": 1}.get(result["verdict"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
