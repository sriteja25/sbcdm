"""
config.py
---------
Central configuration for the SB-CDM framework.

All constants are derived from the paper:
  "Progressive Data Minimisation for Multi-Regulatory Compliance
   in Legal Information Systems" — Chilakamarri et al., RCIS 2026

Retention periods are expressed in calendar days so that the rest of the
codebase can do simple arithmetic without converting units mid-flight.
"""

# ---------------------------------------------------------------------------
# Conveyancing stage definitions (Section 3.2)
# ---------------------------------------------------------------------------
# Stages are listed in chronological order. The position of a stage in this
# list is used as its ordinal value when comparing stages.

STAGES = [
    "initial_quote",    # Step 1  — client enquiry and preliminary quote
    "instructions",     # Step 2  — formal instructions received
    "conflict_check",   # Steps 3-4 — conflict of interest and AML setup
    "risk_assessment",  # Steps 4-5 — AML/KYC due diligence
    "pre_exchange",     # Step 6  — searches, enquiries, pre-exchange checks
    "exchange",         # Step 7  — contracts exchanged
    "completion",       # Step 8  — funds transferred, keys handed over
    "post_completion",  # Steps 9-10 — registration, SDLT, file archival
]

# Maps the Excel "Step N" sheet number to its corresponding stage name.
# Steps 3 and 4 both belong to conflict_check; steps 9 and 10 to post_completion.
STEP_TO_STAGE = {
    1:  "initial_quote",
    2:  "instructions",
    3:  "conflict_check",
    4:  "conflict_check",
    5:  "risk_assessment",
    6:  "pre_exchange",
    7:  "exchange",
    8:  "completion",
    9:  "post_completion",
    10: "post_completion",
}

# ---------------------------------------------------------------------------
# Statutory retention periods (Algorithm 2, Section 3.2)
# ---------------------------------------------------------------------------
# Each value is the minimum number of days data must be kept under the
# named framework. Where a framework specifies years, the day count uses
# 365 days/year for consistency.

RETENTION_PERIODS = {
    # GDPR Art 5(1)(e) — default when no other framework applies
    "GDPR_DEFAULT": 365,

    # Money Laundering Regulations 2017, Regulation 40 — 5 years
    "MLR_2017": 1825,

    # SRA Code of Conduct paragraph 8.3 — 6 years
    "SRA_CODE": 2190,

    # HMRC Self-Assessment record-keeping — 6 years
    "HMRC": 2190,

    # Limitation Act 1980 s.8(1) — 12 years (deeds/property contracts)
    "PROPERTY_LAW": 4380,

    # SRA Accounts Rules — 6 years
    "SRA_CLIENT_ACCOUNTS": 2190,
}

# ---------------------------------------------------------------------------
# Technique selection threshold
# ---------------------------------------------------------------------------
# Retention periods at or above this value (six years) trigger
# ENCRYPTED_ARCHIVE rather than plain RETAIN.  High-sensitivity elements
# (PEP data, source-of-funds evidence, etc.) are also archived regardless
# of their retention period.

ENCRYPTED_ARCHIVAL_THRESHOLD = 2190  # 6 years in days

# ---------------------------------------------------------------------------
# Miscellaneous constants
# ---------------------------------------------------------------------------

# Default cooling-off / grace period applied after a trigger fires (days).
# Can be overridden per-element by the trigger string in the scenario data.
DEFAULT_GRACE_PERIOD = 14

# Uniform 7-year retention used as the baseline in DVRR and ETR calculations
# (Section 4.1).  Reflects common industry practice before SB-CDM.
BASELINE_RETENTION_DAYS = 2555  # 7 years in days
