import re
from .models import DataElement, Technique
from .config import RETENTION_PERIODS, ENCRYPTED_ARCHIVAL_THRESHOLD


def parse_retention_days(retention_string: str) -> int:
    """Parse retention period string from Excel into days."""
    if not retention_string or retention_string.strip() == "":
        return RETENTION_PERIODS["GDPR_DEFAULT"]

    s = retention_string.strip().lower()

    # Immediate / 0 days
    if s in ("immediate", "immediate deletion", "closed immediately", "completion immediately",
             "after otp used"):
        return 0

    # "Never" → treated as parsing the actual statutory period from context
    # We'll handle this by looking for year/day mentions

    # Try to find a primary year/day value
    # 12 years
    if re.search(r'\b12\s*years?\b', s):
        return 4380

    # 7 years
    if re.search(r'\b7\s*years?\b', s) or "minimum 7" in s:
        return 2555

    # 6 years
    if re.search(r'\b6\s*years?\b', s):
        return 2190

    # 6 months
    if re.search(r'\b6\s*months?\b', s):
        return 180

    # 5 years
    if re.search(r'\b5\s*years?\b', s):
        return 1825

    # 2 years
    if re.search(r'\b2\s*years?\b', s):
        return 730

    # 1 year
    if re.search(r'\b1\s*years?\b', s):
        return 365

    # Days
    match = re.search(r'\b(\d+)\s*days?\b', s)
    if match:
        return int(match.group(1))

    # Compound: e.g. "Exchange + 14 days cooling off period"
    match = re.search(r'\+\s*(\d+)\s*days?', s)
    if match:
        return int(match.group(1))

    # Duration of ownership + 12 years
    if "duration of ownership" in s:
        return 4380

    # Life of guarantee + 2 years
    if "life of guarantee" in s:
        return 730

    # "Never" without further detail → use SRA_CODE default (6 years)
    if "never" in s:
        return RETENTION_PERIODS["SRA_CODE"]

    # Default
    return RETENTION_PERIODS["GDPR_DEFAULT"]


def identify_frameworks(justification_string: str, element_name: str) -> list:
    """
    Identify applicable regulatory frameworks from justification text and element name.

    Returns list of {name, days, justification} dicts.
    """
    frameworks = []
    text = (justification_string + " " + element_name).lower()

    # HMRC / tax / SDLT
    if any(kw in text for kw in ["hmrc", "sdlt", "ltt", "tax", "revenue", "self-assessment"]):
        frameworks.append({
            "name": "HMRC",
            "days": RETENTION_PERIODS["HMRC"],
            "justification": "HMRC Self-Assessment",
        })

    # MLR 2017 / AML / KYC
    if any(kw in text for kw in ["money laundering", "mlr", "aml", "kyc", "reg 40", "regulation 40",
                                   "source of funds"]):
        frameworks.append({
            "name": "MLR_2017",
            "days": RETENTION_PERIODS["MLR_2017"],
            "justification": "MLR 2017 Regulation 40",
        })

    # SRA Client Accounts
    if any(kw in text for kw in ["accounts rules", "client accounts", "client account", "srca"]):
        frameworks.append({
            "name": "SRA_CLIENT_ACCOUNTS",
            "days": RETENTION_PERIODS["SRA_CLIENT_ACCOUNTS"],
            "justification": "SRA Client Accounts Rules",
        })

    # SRA Code (general professional rules)
    if any(kw in text for kw in ["sra", "srca", "professional indemnity", "code of conduct",
                                   "professional", "paragraph 8"]):
        # Avoid double-counting if SRA_CLIENT_ACCOUNTS already added
        if not any(f["name"] == "SRA_CLIENT_ACCOUNTS" for f in frameworks):
            frameworks.append({
                "name": "SRA_CODE",
                "days": RETENTION_PERIODS["SRA_CODE"],
                "justification": "SRA Code paragraph 8.3",
            })

    # Property Law / Limitation Act
    if any(kw in text for kw in ["limitation act", "property law", "property", "deed",
                                   "contract enforce", "12 year", "s.8(1)"]):
        frameworks.append({
            "name": "PROPERTY_LAW",
            "days": RETENTION_PERIODS["PROPERTY_LAW"],
            "justification": "Limitation Act 1980 s.8(1)",
        })

    # GDPR
    if any(kw in text for kw in ["gdpr", "minimisation", "minimization", "article 5",
                                   "data protection", "accountability"]):
        frameworks.append({
            "name": "GDPR",
            "days": RETENTION_PERIODS["GDPR_DEFAULT"],
            "justification": "GDPR Article 5(1)(c)",
        })

    return frameworks


def resolve_precedence(element: DataElement) -> dict:
    """
    Algorithm 2: Multi-Regulatory Precedence Resolution.

    Returns:
        {
            "retention_period_days": int,
            "frameworks": [{name, days, justification}, ...],
            "governing_framework": str,
            "justification": str,
            "technique": Technique
        }
    """
    # Parse retention from Excel
    retention_days = parse_retention_days(element.retention_from_excel)

    # Identify frameworks
    frameworks = identify_frameworks(
        element.justification_from_excel,
        element.name,
    )

    # Monotonicity: governing framework is the one with maximum retention
    if frameworks:
        governing = max(frameworks, key=lambda f: f["days"])
        # Most restrictive governs — use actual parsed retention if it's higher
        # (e.g. property law element parsed as 4380 but framework list may show 4380 too)
        effective_days = max(retention_days, governing["days"])
        governing_name = governing["name"]
        justification = governing["justification"]
    else:
        # No framework identified → GDPR default (1 year)
        effective_days = max(retention_days, RETENTION_PERIODS["GDPR_DEFAULT"])
        governing_name = "GDPR"
        justification = "GDPR Art 5(1)(e) - storage limitation"
        frameworks = [{
            "name": "GDPR",
            "days": RETENTION_PERIODS["GDPR_DEFAULT"],
            "justification": "GDPR Art 5(1)(e)",
        }]

    # Technique selection based on retention period threshold
    high_sensitivity = any(kw in element.name.lower() for kw in
                           ["passport", "source of funds", "bank statement", "kyc",
                            "aml", "edd", "enhanced due diligence", "pep", "sanctions"])
    if effective_days >= ENCRYPTED_ARCHIVAL_THRESHOLD or high_sensitivity:
        technique = Technique.ENCRYPTED_ARCHIVE
    else:
        technique = Technique.RETAIN

    return {
        "retention_period_days": effective_days,
        "frameworks": frameworks,
        "governing_framework": governing_name,
        "justification": justification,
        "technique": technique,
    }
