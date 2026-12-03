"""Baseline intake: fixed patterns over the SBC's standard questions. No model.

The SBC form is federally standardized, so the two money questions sit in the same place
in every SBC. Real SBCs still vary in layout, wording and table wrapping, which is where
fixed patterns break.
"""
from __future__ import annotations
import re

MONEY = r"\$\s?[\d,]+(?:\.\d\d)?"


def _section(text: str, start: str, end: str) -> str:
    m = re.search(start, text, re.I | re.S)
    if not m:
        return ""
    rest = text[m.end():]
    e = re.search(end, rest, re.I | re.S)
    return rest[: e.start()] if e else rest[:1500]


def _amounts(seg: str) -> list[str]:
    return [a.replace(" ", "") for a in re.findall(MONEY, seg)]


def _quote_for(text: str, value: str) -> str:
    i = text.find(value) if value else -1
    if i < 0:
        i = text.replace("$ ", "$").find(value)
    if i < 0:
        return ""
    line_start = text.rfind("\n", 0, i) + 1
    line_end = text.find("\n", i)
    return text[line_start: line_end if line_end > 0 else None].strip()


def extract(text: str) -> dict:
    facts: dict[str, dict] = {}

    def put(key, value):
        if value:
            facts[key] = {"value": value, "quote": _quote_for(text, value)}

    ded = _section(text, r"What is the overall\s+deductible\?", r"Are there services covered before")
    a = _amounts(ded)
    for key, idx in (("deductible_individual_in", 0), ("deductible_family_in", 1),
                     ("deductible_individual_out", 2), ("deductible_family_out", 3)):
        if len(a) > idx:
            put(key, a[idx])
    oop = _section(text, r"What is the out.of.pocket\s+limit", r"What is not included in\s+the out.of.pocket")
    a = _amounts(oop)
    for key, idx in (("oop_max_individual_in", 0), ("oop_max_family_in", 1),
                     ("oop_max_individual_out", 2), ("oop_max_family_out", 3)):
        if len(a) > idx:
            put(key, a[idx])

    def row(label, key):
        m = re.search(label + r"[^\n]*?((?:\$[\d,]+\s*copa\w*|\d+%\s*coinsurance|No charge|Not covered)[^\n]{0,40})", text, re.I)
        if m:
            v = m.group(1).strip()
            facts[key] = {"value": v, "quote": m.group(0).strip()}

    row(r"Primary care visit", "pcp_visit_in")
    row(r"Specialist visit", "specialist_visit_in")
    row(r"Urgent care", "urgent_care_in")
    row(r"Emergency room\s+care", "er_facility_in")
    row(r"Generic drugs", "generic_drugs_in")
    row(r"Preventive care", "preventive_in")
    m = re.search(r"Coverage Period:\s*([0-9/]+\s*[-–]\s*[0-9/]+)", text)
    if m:
        facts["coverage_period"] = {"value": m.group(1), "quote": m.group(0)}
    m = re.search(r"Plan Type:\s*([A-Z]{2,4})", text)
    if m:
        facts["plan_type"] = {"value": m.group(1), "quote": m.group(0)}
    return facts
