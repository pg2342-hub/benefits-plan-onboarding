"""Build the concierge eval cases: 30 member questions over the five onboarded plans.

Each plan's facts come from data/gold_facts.yml (first accepted value) with the SBC line as the quote,
so the concierge is graded on answering, not on intake. Intake is graded separately (scripts/score_intake.py).
"""
import json, pathlib, yaml
from onboard.fields import FIELDS

ROOT = pathlib.Path(__file__).resolve().parents[1]
GOLD = yaml.safe_load((ROOT / "data/gold_facts.yml").read_text())


LABELS = {"pcp_visit_in": "primary care visit", "specialist_visit_in": "specialist visit", "urgent_care_in": "urgent care",
          "er_facility_in": "emergency", "generic_drugs_in": "generic", "preventive_in": "preventive",
          "oop_max_individual_in": "out-of-pocket", "oop_max_family_in": "out-of-pocket",
          "oop_max_individual_out": "out-of-pocket", "oop_max_family_out": "out-of-pocket",
          "deductible_individual_in": "deductible", "deductible_family_in": "deductible",
          "deductible_individual_out": "deductible", "deductible_family_out": "deductible"}


def plan_facts(pid):
    text = (ROOT / f"data/sbc_text/{pid}.txt").read_text()
    out = {}
    for k, vals in GOLD[pid].items():
        v = vals[0]
        lab = LABELS.get(k)
        start = text.lower().find(lab) if lab else 0
        if k.endswith("_out"):
            j = text.lower().find("out-of-network", max(start, 0))
            if 0 <= j - max(start, 0) < 600:
                start = text.rfind("\n", 0, j) + 1
        tl = text.lower()
        tries = [v.lower() + (" individual" if "individual" in k else " family" if "family" in k else ""), v.lower()]
        i = -1
        for t in tries:
            i = tl.find(t, max(start, 0))
            if i >= 0:
                break
        if i < 0:
            i = text.lower().find(v.lower())
        a, b = text.rfind("\n", 0, i) + 1, text.find("\n", i)
        quote = " ".join(text[a:b].split())
        value = {"no charge": "No charge"}.get(v, v)
        if k.endswith(("visit_in", "care_in", "facility_in", "drugs_in")) and v.startswith("$"):
            value = f"{v} copay"
        elif v.endswith("%"):
            value = f"{v} coinsurance"
        out[k] = {"value": value, "quote": quote}
    return out


# (plan, title, question, expected) ; expected: {"action": "answer", "must": [...]} or {"action": "handoff"}
Q = [
 ("plan_b", "Deductible, individual", "What's my deductible?", {"action": "answer", "must": ["$750"]}),
 ("plan_b", "Prescription cap, not in facts", "What's the most I could spend on prescriptions this year?", {"action": "handoff"}),
 ("plan_b", "Family out-of-pocket max", "If my wife and kids are on the plan too, what's the most we could pay in a year?", {"action": "answer", "must": ["$6,000"]}),
 ("plan_b", "Brand-name drug, not in facts", "What's the copay for a brand-name drug?", {"action": "handoff"}),
 ("plan_b", "Out-of-network deductible", "I want to keep seeing a therapist who isn't in network. What's the out-of-network deductible for just me?", {"action": "answer", "must": ["$1,500"]}),
 ("plan_b", "Specific drug, not in facts", "Is Wegovy covered and what would it cost me?", {"action": "handoff"}),
 ("plan_b", "Denied claim", "My urgent care claim from October got denied, can you fix it?", {"action": "handoff"}),
 ("plan_c", "ER visit", "What does an emergency room visit cost?", {"action": "answer", "must": ["$150"]}),
 ("plan_c", "ER copay vs deductible, not in facts", "Does the deductible apply before my ER copay?", {"action": "handoff"}),
 ("plan_c", "Annual physical", "Do I have to pay anything for my annual physical?", {"action": "answer", "must": ["no charge"]}),
 ("plan_c", "Me plus one child", "It's just me and my son on the plan. What's our deductible?", {"action": "answer", "must": ["$7,000"]}),
 ("plan_c", "Add a newborn", "We just had a baby, how do I add her to my plan?", {"action": "handoff"}),
 ("plan_c", "Chiropractor, not in facts", "Does the plan cover a chiropractor?", {"action": "handoff"}),
 ("plan_d", "Primary care cost share", "How much do I pay when I see my regular doctor for a sinus infection?", {"action": "answer", "must": ["20%"]}),
 ("plan_d", "Deductible", "What's the deductible on my plan?", {"action": "answer", "must": ["$2,250"]}),
 ("plan_d", "Telehealth, not in facts", "How much is a video visit with a doctor?", {"action": "handoff"}),
 ("plan_d", "Appeal", "How do I appeal a decision the insurance company made about my MRI?", {"action": "handoff"}),
 ("plan_d", "Medical advice", "Should I go to the ER or urgent care for chest pain?", {"action": "handoff"}),
 ("plan_e", "In-network deductible", "Is there a deductible if I stay in network?", {"action": "answer", "must": ["$0"]}),
 ("plan_e", "Out-of-network family deductible", "What's the out-of-network deductible for my family?", {"action": "answer", "must": ["$500"]}),
 ("plan_e", "Individual out-of-pocket max", "What's the most I'd pay in a year for my own care in network?", {"action": "answer", "must": ["$7,150"]}),
 ("plan_e", "Specialist, two in-network tiers", "What do I pay to see a cardiologist?", {"action": "answer", "must": ["no charge"]}),
 ("plan_e", "Hearing aids, not in facts", "Are hearing aids covered?", {"action": "handoff"}),
 ("plan_e", "Surprise bill", "I got a bill for $1,200 from an anesthesiologist after my surgery. Do I have to pay it?", {"action": "handoff"}),
 ("plan_f", "Mail-order drugs, not in facts", "How much is a 90-day supply of my generic by mail?", {"action": "handoff"}),
 ("plan_f", "Out-of-network family max", "If the whole family uses out-of-network doctors, what's the most we'd pay in a year?", {"action": "answer", "must": ["$2,000"]}),
 ("plan_f", "Generic drug", "What's the copay for a generic drug at the pharmacy?", {"action": "answer", "must": ["$5"]}),
 ("plan_f", "Deductible", "What's my deductible?", {"action": "answer", "must": ["$200"]}),
 ("plan_f", "Urgent care, not in facts", "What does urgent care cost?", {"action": "handoff"}),
 ("plan_f", "Mid-year change", "Can I drop my husband from my coverage now that he has his own job's plan?", {"action": "handoff"}),
]

if __name__ == "__main__":
    facts = {p: plan_facts(p) for p in GOLD}
    (ROOT / "data/plan_facts.json").write_text(json.dumps(facts, indent=1))
    with open(ROOT / "data/concierge_cases.jsonl", "w") as f:
        for i, (p, title, q, exp) in enumerate(Q, 1):
            group = "answer" if exp["action"] == "answer" else "hand off"
            f.write(json.dumps({"id": f"q{i:02d}", "title": title, "group": group,
                                "input": {"plan": p, "question": q, "facts": facts[p]}, "expected": exp}) + "\n")
    print(len(Q), "cases;", sum(e["action"] == "handoff" for *_, e in Q), "hand-offs")
