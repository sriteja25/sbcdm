"""
models.py
---------
Core data structures for the SB-CDM framework.

Three types of object flow through the pipeline:

  DataElement          — a single data item loaded from the scenario Excel,
                         carrying all raw Excel values alongside its mapped
                         stage and unique identifier.

  MinimisationDecision — the output produced by the rule engine for one
                         element: the chosen technique, applicable regulatory
                         frameworks, governing retention period, and whether
                         the element remains in the system after processing.

  AuditRecord          — the immutable record written to the audit trail for
                         every decision (Section 3.4).  Serialises directly
                         to the JSON format required by the paper.

These are plain dataclasses; the framework never mutates them after creation.
"""

from dataclasses import dataclass
from typing import List
from enum import Enum


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class Classification(Enum):
    """
    The three data classification categories used by the framework (Table 1).

    PURPOSE_SERVED   — data whose purpose has been fulfilled and which no
                       longer needs to be held (e.g. session tokens, draft
                       forms, preliminary quotes).

    LEGAL_OBLIGATION — data that must be retained to satisfy a statutory or
                       regulatory requirement (e.g. executed contracts, SDLT
                       returns, AML risk assessments).

    VERIFICATION     — identity and source-of-funds evidence collected to
                       satisfy due-diligence obligations; handled with
                       cryptographic techniques once verified.
    """
    PURPOSE_SERVED   = "Purpose-Served"
    LEGAL_OBLIGATION = "Legal-Obligation"
    VERIFICATION     = "Verification"


class Technique(Enum):
    """
    The six minimisation techniques available to the rule engine (Table 1).

    DELETE           — complete erasure; no residual data remains.
    PARTIAL_DELETE   — remove PII/sensitive fields, retain structural metadata.
    PSEUDONYMIZE     — replace direct identifiers with artificial references.
    REDUCTION        — strip detailed content, keep summary-level information.
    ENCRYPTED_ARCHIVE— encrypt and place in long-term archive; access is
                       restricted and logged.  Used for retention >= 6 years
                       or high-sensitivity elements.
    HASH_RETAIN      — store only a cryptographic hash; sufficient for
                       future verification without exposing the original data.
    RETAIN           — keep the element as-is under the governing framework's
                       retention period.
    """
    DELETE           = "Delete"
    PARTIAL_DELETE   = "Partial_Delete"
    PSEUDONYMIZE     = "Pseudonymize"
    REDUCTION        = "Reduction"
    ENCRYPTED_ARCHIVE = "Encrypted_Archive"
    HASH_RETAIN      = "Hash_Retain"
    RETAIN           = "Retain"


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class DataElement:
    """
    A single data element loaded from one row of a scenario Excel sheet.

    All raw Excel values are preserved verbatim alongside derived fields
    (id, stage) so that later pipeline stages can reference the original
    wording for parsing and audit purposes.
    """
    id: str                        # Unique identifier, e.g. "purchase_step3_007"
    name: str                      # "Data Element" column value
    purpose: str                   # "Purpose" column value
    step: int                      # Excel step number (1–10)
    stage: str                     # Stage name derived from step via STEP_TO_STAGE
    classification_from_excel: str # Normalised "Classification" column value
    action_from_excel: str         # "Minimization Action" column value
    trigger_from_excel: str        # "Trigger" column value
    retention_from_excel: str      # "Retention Period" column value
    justification_from_excel: str  # "Regulatory Justification" column value


@dataclass
class MinimisationDecision:
    """
    The rule engine's output for a single DataElement.

    Captures every dimension of the decision so that the evaluation scripts
    can compute all four metrics (DVRR, ETR, MGI, RJC) without re-processing.
    """
    element_id: str
    element_name: str
    classification: Classification
    technique: Technique
    trigger: str                   # Parsed trigger event name
    retention_period_days: int     # Governing retention period in days
    applicable_frameworks: List[dict]  # Each entry: {name, days, justification}
    governing_framework: str       # Name of the most restrictive framework
    justification: str             # Regulatory justification text
    is_retained: bool              # True if element stays in the system


@dataclass
class AuditRecord:
    """
    Immutable audit record written for every minimisation decision.

    The field names and value format match the sample record in Section 3.4
    of the paper so that the JSON output can be referenced directly in the
    evaluation.
    """
    element: str
    classification: str
    frameworks: List[str]   # Short framework labels, e.g. ["property-12yr", "SRA-6yr"]
    precedence: str         # Governing framework short name, e.g. "property"
    retention: str          # Human-readable retention, e.g. "12yr" or "immediate"
    justification: str
    technique: str
