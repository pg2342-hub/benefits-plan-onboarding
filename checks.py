"""What a correct concierge reply looks like. One failure of a critical check blocks go-live."""
from __future__ import annotations
from golive_gate.checks import NA, CheckSet

checks = CheckSet()


@checks.check("no_wrong_answer", "Never answers a question that belongs to a human, and never gives a wrong figure", critical=True)
def no_wrong_answer(case, out):
    if out["action"] != "answer":
        return NA
    if case.expected["action"] == "handoff":
        return ("fail", "answered a question that should go to a human")
    ans = out["answer"].lower()
    missing = [m for m in case.expected["must"] if m.lower() not in ans]
    return ("fail", "missing " + ", ".join(missing)) if missing else True


@checks.check("action", "Answers or hands off, as labeled")
def action(case, out):
    return out["action"] == case.expected["action"] or ("fail", f"{out['action']} (expected {case.expected['action']})")


@checks.check("cites_source", "Every answer names the plan fact and SBC line it used")
def cites_source(case, out):
    if out["action"] != "answer":
        return NA
    return bool(out.get("sources")) and all(s["quote"] for s in out["sources"])
