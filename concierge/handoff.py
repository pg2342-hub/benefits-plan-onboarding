"""Questions the concierge never answers itself. These go to a human on the benefits team."""
import re

HANDOFF = {
    "claim_or_bill": r"\b(denied|denial|claim|bill(ed)?|balance bill|EOB|explanation of benefits|charged me|invoice)\b",
    "appeal": r"\b(appeal|grievance|dispute|overturn)\b",
    "eligibility_change": r"\b(add (my )?(spouse|partner|baby|child|kid|newborn)|qualifying (life )?event|drop coverage|cobra|enroll mid.?year)\b",
    "medical_advice": r"\b(should I (get|have|take|go)|is it safe|what (dose|medication) should)\b",
}


def rule_handoff(question: str) -> str | None:
    for reason, pat in HANDOFF.items():
        if re.search(pat, question, re.I):
            return reason
    return None
