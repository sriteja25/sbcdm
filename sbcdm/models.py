from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum


class Classification(Enum):
    PURPOSE_SERVED = "Purpose-Served"
    LEGAL_OBLIGATION = "Legal-Obligation"
    VERIFICATION = "Verification"


class Technique(Enum):
    DELETE = "Delete"
    PARTIAL_DELETE = "Partial_Delete"
    PSEUDONYMIZE = "Pseudonymize"
    REDUCTION = "Reduction"
    ENCRYPTED_ARCHIVE = "Encrypted_Archive"
    HASH_RETAIN = "Hash_Retain"
    RETAIN = "Retain"


@dataclass
class DataElement:
    """A single data element from a conveyancing transaction."""
    id: str
    name: str
    purpose: str
    step: int
    stage: str
    classification_from_excel: str
    action_from_excel: str
    trigger_from_excel: str
    retention_from_excel: str
    justification_from_excel: str


@dataclass
class MinimisationDecision:
    """Output of the rule engine for a single element."""
    element_id: str
    element_name: str
    classification: Classification
    technique: Technique
    trigger: str
    retention_period_days: int
    applicable_frameworks: List[dict]
    governing_framework: str
    justification: str
    is_retained: bool


@dataclass
class AuditRecord:
    """Immutable JSON audit record per Section 3.4."""
    element: str
    classification: str
    frameworks: List[str]
    precedence: str
    retention: str
    justification: str
    technique: str
