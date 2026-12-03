"""Guardrails shared by every concierge setup. Rules decide what reaches the member.

1. A question that matches a handoff rule goes to a human, whatever the setup said.
2. An answer must name at least one loaded fact, and every dollar amount or percentage in the
   answer must appear in the facts it named. Otherwise it goes to a human instead.
"""
from __future__ import annotations
import re
from .handoff import rule_handoff


def guard(question: str, facts: dict, proposed: dict) -> dict:
    r = rule_handoff(question)
    if r:
        return {"action": "handoff", "reason": r, "keys": [], "answer": "", "guard": "handoff rule"}
    if proposed.get("action") != "answer":
        return {"action": "handoff", "reason": proposed.get("reason") or "not_in_plan_documents", "keys": [], "answer": "", "guard": ""}
    keys = [k for k in proposed.get("keys", []) if k in facts]
    if not keys:
        return {"action": "handoff", "reason": "not_in_plan_documents", "keys": [], "answer": "", "guard": "no loaded fact cited"}
    cited = " ".join(facts[k]["value"] for k in keys).replace(" ", "")
    for num in re.findall(r"\$\d+(?:,\d{3})*(?:\.\d\d)?|\d+%", proposed.get("answer", "")):
        if num.replace(" ", "") not in cited:
            return {"action": "handoff", "reason": "not_in_plan_documents", "keys": [], "answer": "",
                    "guard": f"{num} is not in the cited facts"}
    return {"action": "answer", "reason": "none", "keys": keys, "answer": proposed["answer"], "guard": "",
            "sources": [{"key": k, "quote": facts[k]["quote"]} for k in keys]}
