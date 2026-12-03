"""The plan facts every new employer's plans are turned into. One row per fact, each with the exact SBC words it came from."""

FIELDS = {
    "plan_type": "Plan type as the SBC states it (PPO, HMO, EPO, POS, HDHP)",
    "coverage_period": "Coverage period dates",
    "deductible_individual_in": "Overall deductible, individual, in-network",
    "deductible_family_in": "Overall deductible, family, in-network",
    "deductible_individual_out": "Overall deductible, individual, out-of-network",
    "deductible_family_out": "Overall deductible, family, out-of-network",
    "oop_max_individual_in": "Out-of-pocket limit, individual, in-network",
    "oop_max_family_in": "Out-of-pocket limit, family, in-network",
    "oop_max_individual_out": "Out-of-pocket limit, individual, out-of-network",
    "oop_max_family_out": "Out-of-pocket limit, family, out-of-network",
    "pcp_visit_in": "Primary care visit, in-network cost share",
    "specialist_visit_in": "Specialist visit, in-network cost share",
    "urgent_care_in": "Urgent care, in-network cost share",
    "er_facility_in": "Emergency room facility fee, in-network cost share",
    "generic_drugs_in": "Generic drugs (tier 1), in-network retail cost share",
    "preventive_in": "Preventive care / screening / immunization, in-network cost share",
}
DOLLAR_FIELDS = [k for k in FIELDS if k.startswith(("deductible", "oop_max"))]
