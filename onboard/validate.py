"""Rules decide. A fact is loaded only when its quote is in the SBC text and contains the value.
Then the numbers must hang together; anything that does not goes on the load report for a human.
"""
from __future__ import annotations
import re
from .fields import FIELDS, DOLLAR_FIELDS


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def money(v: str | None) -> float | None:
    m = re.search(r"\$\s?([\d,]+(?:\.\d\d)?)", v or "")
    return float(m.group(1).replace(",", "")) if m else None


def validate(text: str, facts: dict) -> dict:
    t = _norm(text)
    loaded, dropped, issues = {}, [], []
    for k, f in facts.items():
        q, v = _norm(f.get("quote")), _norm(f.get("value"))
        core = _norm(re.sub(r"\s*(copay\w*|coinsurance).*", "", f.get("value", ""), flags=re.I)) or v
        if not q or q not in t:
            dropped.append({"key": k, "why": "quote not found in the SBC"})
        elif core and core.replace(" ", "") not in q.replace(" ", "") and v not in ("not applicable",):
            dropped.append({"key": k, "why": "quote does not contain the value"})
        else:
            loaded[k] = f
    g = lambda k: money(loaded.get(k, {}).get("value"))
    for ind, fam in (("deductible_individual_in", "deductible_family_in"), ("oop_max_individual_in", "oop_max_family_in"),
                     ("deductible_individual_out", "deductible_family_out"), ("oop_max_individual_out", "oop_max_family_out")):
        if g(ind) is not None and g(fam) is not None and g(fam) < g(ind):
            issues.append(f"{fam} is below {ind}")
    for d, o in (("deductible_individual_in", "oop_max_individual_in"), ("deductible_family_in", "oop_max_family_in")):
        if g(d) is not None and g(o) is not None and g(o) < g(d):
            issues.append(f"{o} is below {d}")
    for f in DOLLAR_FIELDS:
        if f.endswith("_in") and f not in loaded:
            issues.append(f"{f} missing")
    missing = [k for k in FIELDS if k not in loaded]
    return {"facts": loaded, "dropped": dropped, "issues": issues, "missing": missing,
            "status": "ready" if not issues and not dropped else "needs_review"}
