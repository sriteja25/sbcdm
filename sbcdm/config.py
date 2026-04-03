# Eight conveyancing stages (Section 3.2)
STAGES = [
    "initial_quote",
    "instructions",
    "conflict_check",
    "risk_assessment",
    "pre_exchange",
    "exchange",
    "completion",
    "post_completion",
]

# Step number to stage mapping for Excel loading
STEP_TO_STAGE = {
    1: "initial_quote",
    2: "instructions",
    3: "conflict_check",
    4: "conflict_check",
    5: "risk_assessment",
    6: "pre_exchange",
    7: "exchange",
    8: "completion",
    9: "post_completion",
    10: "post_completion",
}

# Regulatory retention periods in DAYS (Algorithm 2, Section 3.2)
RETENTION_PERIODS = {
    "GDPR_DEFAULT": 365,
    "MLR_2017": 1825,
    "SRA_CODE": 2190,
    "HMRC": 2190,
    "PROPERTY_LAW": 4380,
    "SRA_CLIENT_ACCOUNTS": 2190,
}

# Encrypted archival threshold: retention >= this value triggers ENCRYPTED_ARCHIVE
ENCRYPTED_ARCHIVAL_THRESHOLD = 2190  # 6 years

# Default grace period in days (Section 3.4)
DEFAULT_GRACE_PERIOD = 14

# Baseline uniform retention for comparison (Section 4.1)
BASELINE_RETENTION_DAYS = 2555  # 7 years
