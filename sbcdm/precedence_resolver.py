"""
precedence_resolver.py
----------------------
Implements Algorithm 2 — Multi-Regulatory Precedence Resolution.

The core idea is simple: when multiple regulatory frameworks apply to the same
data element, the one imposing the longest retention period governs.  This
ensures the framework never accidentally destroys data that another regulation
still requires to be kept (monotonicity property, Section 3.2).

Two helper functions feed into the main resolver:

  parse_retention_days()   — converts the free-text "Retention Period" column
                             from the scenario Excel into an integer number of
                             days.  The Excel contains roughly 60 distinct
                             retention strings, so this function handles a wide
                             range of formats.

  identify_frameworks()    — scans the justification text and element name for
                             keywords associated with each regulatory framework
                             and returns the set of applicable frameworks with
                             their required retention periods.

Technique selection
-------------------
Once the governing framework and effective retention period are determined,
the resolver also recommends a storage technique:

  ENCRYPTED_ARCHIVE  — retention >= 6 years (ENCRYPTED_ARCHIVAL_THRESHOLD)
                       or the element contains high-sensitivity personal data
  RETAIN             — all other cases

The actual technique used by the rule engine comes from the Excel (ground
truth), not from this recommendation; the recommendation is provided for
validation and for use in production extensions of the framework.
"""

import re
from .models import DataElement, Technique
from .config import RETENTION_PERIODS, ENCRYPTED_ARCHIVAL_THRESHOLD


# ---------------------------------------------------------------------------
# Retention period parsing
# ---------------------------------------------------------------------------

def parse_retention_days(retention_string: str) -> int:
    """
    Convert a retention period string from the scenario Excel into days.

    The function works through a priority-ordered set of patterns, from
    longest period (12 years) down to shortest (days).  Compound strings
    such as "Exchange + 2 years" or "File setup + 14 days cooling off period"
    are handled by matching the numeric portion after the "+" sign.

    Returns GDPR_DEFAULT (365 days) when the string is empty or unrecognised.
    Returns 0 for immediate / on-use deletion strings.
    """
    if not retention_string or retention_string.strip() == "":
        return RETENTION_PERIODS["GDPR_DEFAULT"]

    s = retention_string.strip().lower()

    # Immediate deletion — no retention at all.
    if s in ("immediate", "immediate deletion", "closed immediately",
             "completion immediately", "after otp used"):
        return 0

    # Named year values — matched in descending order so that "12 years" is
    # not accidentally caught by the "2 years" pattern.
    if re.search(r'\b12\s*years?\b', s):
        return 4380

    if re.search(r'\b7\s*years?\b', s) or "minimum 7" in s:
        return 2555

    if re.search(r'\b6\s*years?\b', s):
        return 2190

    if re.search(r'\b6\s*months?\b', s):
        return 180

    if re.search(r'\b5\s*years?\b', s):
        return 1825

    if re.search(r'\b2\s*years?\b', s):
        return 730

    if re.search(r'\b1\s*years?\b', s):
        return 365

    # Plain day count (e.g. "90 days", "30 days").
    match = re.search(r'\b(\d+)\s*days?\b', s)
    if match:
        return int(match.group(1))

    # Compound offset such as "Exchange + 14 days cooling off period".
    match = re.search(r'\+\s*(\d+)\s*days?', s)
    if match:
        return int(match.group(1))

    # Special narrative retention strings.
    if "duration of ownership" in s:
        # Property deeds — owner retains for life plus 12-year limitation period
        return 4380

    if "life of guarantee" in s:
        return 730

    # "Never" with no qualifying period — default to SRA 6-year minimum.
    if "never" in s:
        return RETENTION_PERIODS["SRA_CODE"]

    return RETENTION_PERIODS["GDPR_DEFAULT"]


# ---------------------------------------------------------------------------
# Framework identification
# ---------------------------------------------------------------------------

def identify_frameworks(justification_string: str, element_name: str) -> list:
    """
    Identify which regulatory frameworks apply to an element.

    Both the regulatory justification text and the element name are searched
    for framework-specific keywords.  Each identified framework is returned
    as a dict with its required retention period so that the caller can apply
    the most-restrictive-governs rule.

    Returns
    -------
    list of dicts, each with keys: name, days, justification
    """
    frameworks = []
    text = (justification_string + " " + element_name).lower()

    # HMRC — covers SDLT, LTT, income tax, and self-assessment records.
    if any(kw in text for kw in ["hmrc", "sdlt", "ltt", "tax", "revenue", "self-assessment"]):
        frameworks.append({
            "name": "HMRC",
            "days": RETENTION_PERIODS["HMRC"],
            "justification": "HMRC Self-Assessment",
        })

    # Money Laundering Regulations 2017 — AML, KYC, and source-of-funds records.
    if any(kw in text for kw in ["money laundering", "mlr", "aml", "kyc",
                                   "reg 40", "regulation 40", "source of funds"]):
        frameworks.append({
            "name": "MLR_2017",
            "days": RETENTION_PERIODS["MLR_2017"],
            "justification": "MLR 2017 Regulation 40",
        })

    # SRA Accounts Rules — client money and related financial records.
    if any(kw in text for kw in ["accounts rules", "client accounts", "client account", "srca"]):
        frameworks.append({
            "name": "SRA_CLIENT_ACCOUNTS",
            "days": RETENTION_PERIODS["SRA_CLIENT_ACCOUNTS"],
            "justification": "SRA Client Accounts Rules",
        })

    # SRA Code of Conduct — general professional obligations.
    # Only added if SRA_CLIENT_ACCOUNTS has not already been recorded to avoid
    # double-counting two branches of the same regulator.
    if any(kw in text for kw in ["sra", "srca", "professional indemnity",
                                   "code of conduct", "professional", "paragraph 8"]):
        if not any(f["name"] == "SRA_CLIENT_ACCOUNTS" for f in frameworks):
            frameworks.append({
                "name": "SRA_CODE",
                "days": RETENTION_PERIODS["SRA_CODE"],
                "justification": "SRA Code paragraph 8.3",
            })

    # Limitation Act 1980 — executed contracts, deeds, and property documents.
    if any(kw in text for kw in ["limitation act", "property law", "property", "deed",
                                   "contract enforce", "12 year", "s.8(1)"]):
        frameworks.append({
            "name": "PROPERTY_LAW",
            "days": RETENTION_PERIODS["PROPERTY_LAW"],
            "justification": "Limitation Act 1980 s.8(1)",
        })

    # GDPR — data-minimisation and accountability obligations.
    if any(kw in text for kw in ["gdpr", "minimisation", "minimization",
                                   "article 5", "data protection", "accountability"]):
        frameworks.append({
            "name": "GDPR",
            "days": RETENTION_PERIODS["GDPR_DEFAULT"],
            "justification": "GDPR Article 5(1)(c)",
        })

    return frameworks


# ---------------------------------------------------------------------------
# Main resolver
# ---------------------------------------------------------------------------

def resolve_precedence(element: DataElement) -> dict:
    """
    Algorithm 2: determine the governing framework and retention period.

    Steps:
      1. Parse the retention period from the Excel string.
      2. Identify all applicable regulatory frameworks.
      3. Select the framework with the longest retention period (most
         restrictive governs — monotonicity property).
      4. If no frameworks are identified, default to GDPR (365 days).
      5. Choose a storage technique based on the effective retention period
         and element sensitivity.

    Returns
    -------
    dict with keys:
        retention_period_days : int
        frameworks            : list of {name, days, justification}
        governing_framework   : str
        justification         : str
        technique             : Technique
    """
    retention_days = parse_retention_days(element.retention_from_excel)
    frameworks = identify_frameworks(element.justification_from_excel, element.name)

    if frameworks:
        governing = max(frameworks, key=lambda f: f["days"])
        # The effective period is the larger of what the Excel states and what
        # the governing framework mandates, so we never under-retain.
        effective_days = max(retention_days, governing["days"])
        governing_name = governing["name"]
        justification = governing["justification"]
    else:
        # No framework could be identified — fall back to GDPR minimum.
        effective_days = max(retention_days, RETENTION_PERIODS["GDPR_DEFAULT"])
        governing_name = "GDPR"
        justification = "GDPR Art 5(1)(e) — storage limitation"
        frameworks = [{
            "name": "GDPR",
            "days": RETENTION_PERIODS["GDPR_DEFAULT"],
            "justification": "GDPR Art 5(1)(e)",
        }]

    # High-sensitivity elements are archived regardless of retention period.
    high_sensitivity = any(kw in element.name.lower() for kw in [
        "passport", "source of funds", "bank statement", "kyc",
        "aml", "edd", "enhanced due diligence", "pep", "sanctions",
    ])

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
