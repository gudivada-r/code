"""What Texas pays a community college for each outcome, and how Aura counts "close to one".

Rates: 19 Texas Administrative Code 13.669, adopted July 22, 2026 for fiscal year 2027 on.
Check them again each summer, when the state sets the next year's rates.
"""

# credential: (standard rate, rate in a high-demand field)
RATES = {
    "bachelor": (3500, 4500),
    "associate": (3500, 4500),
    "advanced_cert": (1750, 3500),
    "level2_cert": (1750, 3500),
    "level1_cert": (1750, 3500),
    "skills_award": (1000, 1250),
}
TRANSFER_RATE = 3500
DUAL_CREDIT_RATE = 3500
OUTCOME_HOURS = 15  # credit hours a transfer or dual credit student needs before the state counts them

LABELS = {
    "bachelor": "Bachelor's degree",
    "associate": "Associate degree",
    "advanced_cert": "Advanced technical certificate",
    "level2_cert": "Level 2 certificate",
    "level1_cert": "Level 1 certificate",
    "skills_award": "Occupational skills award",
}
# The state counts one credential of each type per student in five years, or two Level 1 certificates.
REPEAT_YEARS = 5
REPEAT_LIMIT = {"level1_cert": 2}

WEIGHTS_TEXT = (
    "The state adds 20% for a student with financial need, 20% for one who was not college-ready, "
    "and 40% for one aged 25 or older."
)
SOURCE = {
    "label": "Texas Administrative Code, section 13.669",
    "url": "https://www.sos.texas.gov/texreg/archive/August72026/tables-and-graphics/202603127-2.pdf",
    "year": "State fiscal year 2027",
    "checked": "January 2, 2027",
}


def credential_rate(credential: str, high_demand: bool) -> int:
    return RATES[credential][1 if high_demand else 0]


def rate_table() -> list:
    rows = [{"outcome": LABELS[k], "standard": s, "high_demand": h} for k, (s, h) in RATES.items()]
    rows.append({"outcome": "Transfer to a university with 15 or more hours", "standard": TRANSFER_RATE, "high_demand": None})
    rows.append({"outcome": "15 hours of dual credit in high school", "standard": DUAL_CREDIT_RATE, "high_demand": None})
    return rows
