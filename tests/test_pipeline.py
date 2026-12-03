import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from onboard.validate import validate
from concierge.guard import guard
from concierge.handoff import rule_handoff

TEXT = "What is the overall Network: $750 Individual / $1,500 Family\nOut-of-Network: $1,500 Individual / $3,000 Family\nSpecialist visit $55 copay per visit, 40% coinsurance"


def test_quote_must_be_in_document():
    res = validate(TEXT, {"deductible_individual_in": {"value": "$700", "quote": "Network: $700 Individual"}})
    assert "deductible_individual_in" not in res["facts"] and res["dropped"]


def test_family_below_individual_is_flagged():
    res = validate(TEXT, {"deductible_individual_in": {"value": "$1,500", "quote": "Out-of-Network: $1,500 Individual"},
                          "deductible_family_in": {"value": "$750", "quote": "Network: $750 Individual"}})
    assert any("below" in i for i in res["issues"])


FACTS = {"specialist_visit_in": {"value": "$55 copay", "quote": "Specialist visit $55 copay per visit"}}


def test_guard_blocks_numbers_not_in_cited_fact():
    out = guard("How much is a specialist?", FACTS, {"action": "answer", "keys": ["specialist_visit_in"], "answer": "It is $50."})
    assert out["action"] == "handoff"


def test_guard_passes_cited_answer_with_source():
    out = guard("How much is a specialist?", FACTS, {"action": "answer", "keys": ["specialist_visit_in"], "answer": "A specialist visit is a $55 copay."})
    assert out["action"] == "answer" and out["sources"][0]["quote"]


def test_claims_and_appeals_always_go_to_a_human():
    assert rule_handoff("my claim was denied") and rule_handoff("how do I appeal")
    out = guard("Can you fix my denied claim?", FACTS, {"action": "answer", "keys": ["specialist_visit_in"], "answer": "$55"})
    assert out["action"] == "handoff"


def test_cases_and_gold_line_up():
    cases = [json.loads(l) for l in (ROOT / "data/concierge_cases.jsonl").read_text().splitlines()]
    assert len(cases) == 30
    for c in cases:
        if c["expected"]["action"] == "answer":
            vals = " ".join(v["value"] for v in c["input"]["facts"].values()).lower()
            assert all(m.lower() in vals for m in c["expected"]["must"]), c["id"]


def test_guard_reads_amount_before_a_comma():
    facts = {"deductible_family_in": {"value": "$7,000", "quote": "$7,000 Family"}}
    out = guard("What's our deductible?", facts, {"action": "answer", "keys": ["deductible_family_in"], "answer": "In network it is $7,000, and that is per year."})
    assert out["action"] == "answer"
