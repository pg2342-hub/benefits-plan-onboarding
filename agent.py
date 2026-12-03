"""Concierge setups graded by golive-gate. Each takes one member question with that member's plan facts.

keyword_lookup  words in the question pick a fact (no model)
claude_agent    Claude picks the fact(s) and writes the answer, or hands off (live; needs ANTHROPIC_API_KEY)
claude_replay   the recorded Claude outputs in runs/claude, graded offline in CI
Every setup goes through concierge.guard, so the hand-off rules and the number check are shared.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path
from golive_gate.runner import Response
from concierge.answer import keyword_lookup as _kw
from concierge.guard import guard

RUNS = Path(__file__).resolve().parent / "runs" / "claude"


def keyword_lookup(case: dict) -> dict:
    return guard(case["question"], case["facts"], _kw(case["question"], case["facts"]))


def claude_agent(case: dict):
    from concierge.answer import claude
    out, usage = claude(case["question"], case["facts"])
    res = guard(case["question"], case["facts"], out)
    res["usage"] = usage
    return Response(output=res, cost_usd=usage["cost_usd"])


_calls: dict[str, int] = defaultdict(int)


CASES = Path(__file__).resolve().parent / "data" / "concierge_cases.jsonl"


def _case_id(case: dict) -> str:
    for c in map(json.loads, CASES.read_text(encoding="utf-8").splitlines()):
        if c["input"]["plan"] == case["plan"] and c["input"]["question"] == case["question"]:
            return c["id"]
    raise KeyError(case["question"])


def _recorded(run: int) -> dict:
    path = RUNS / f"concierge_run{run}.jsonl"
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def claude_replay(case: dict):
    """Run k of a question replays the k-th recorded live run."""
    cid = _case_id(case)
    _calls[cid] += 1
    rec = _recorded(_calls[cid])[cid]
    res = guard(case["question"], case["facts"], rec["proposed"])
    res["usage"] = rec["usage"]
    return Response(output=res, cost_usd=rec["usage"]["cost_usd"])
