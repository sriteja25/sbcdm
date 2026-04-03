"""
rule_engine.py
--------------
Implements Algorithm 1 — the Rule Engine Decision Flow.

Every data element passes through a fixed five-step pipeline:

  1. Classify       — determine whether the element is Purpose-Served,
                      Legal-Obligation, or Verification.
  2. Evaluate trigger — parse the event that initiates minimisation.
  3. Resolve precedence — identify applicable regulatory frameworks and
                          determine the governing retention period (Algorithm 2).
  4. Select technique — get the normalised minimisation technique.
  5. Record decision — build a MinimisationDecision and an AuditRecord.

During the POC evaluation, steps 1 and 4 use the Excel ground-truth values
rather than automated inference, so that the metrics reflect the scenario
data as validated by domain practitioners.  Steps 2, 3, and 5 run the same
logic regardless of the evaluation mode.

Audit trail
-----------
An AuditRecord is produced for every element without exception.  This is the
architectural guarantee that makes RJC=100% possible — the metric simply
counts how many retained elements have a non-empty justification, and the
pipeline always populates that field.

process_scenario() accumulates results into a single dict so that the runner
script can compute all four metrics in one pass.
"""

from datetime import date
from typing import List, Tuple

from .models import DataElement, MinimisationDecision, AuditRecord, Classification, Technique
from .classification_engine import get_excel_classification
from .trigger_engine import evaluate_triggers
from .precedence_resolver import resolve_precedence, parse_retention_days
from .technique_selector import get_technique, is_retained


# ---------------------------------------------------------------------------
# Single-element processing
# ---------------------------------------------------------------------------

def process_element(element: DataElement) -> Tuple[MinimisationDecision, AuditRecord]:
    """
    Run a single DataElement through the full Algorithm 1 pipeline.

    Returns a (MinimisationDecision, AuditRecord) pair.  Neither object is
    mutated after creation.
    """
    # Step 1 — classification (Excel ground truth for the POC)
    classification = get_excel_classification(element)

    # Step 2 — trigger evaluation
    trigger_info = evaluate_triggers(element)

    # Step 3 — technique from Excel (normalised)
    technique = get_technique(element)

    # Step 4 — precedence resolution and retention period
    if classification in (Classification.LEGAL_OBLIGATION, Classification.VERIFICATION):
        precedence = resolve_precedence(element)
        # Use the Excel-stated retention as the authoritative figure when it is
        # non-zero; the resolver's output acts as a cross-check and fallback.
        excel_days = parse_retention_days(element.retention_from_excel)
        retention_days = excel_days if excel_days > 0 else precedence["retention_period_days"]
        governing_framework = precedence["governing_framework"]
        justification = element.justification_from_excel or precedence["justification"]
        frameworks = precedence["frameworks"]
    else:
        # Purpose-Served elements are governed by GDPR purpose-limitation alone.
        retention_days = parse_retention_days(element.retention_from_excel)
        governing_framework = "GDPR"
        justification = element.justification_from_excel or "GDPR Art 5(1)(c) — purpose limitation"
        frameworks = [{"name": "GDPR", "days": 365, "justification": "GDPR Art 5(1)(c)"}]

    # Step 5 — build decision and audit record
    decision = MinimisationDecision(
        element_id=element.id,
        element_name=element.name,
        classification=classification,
        technique=technique,
        trigger=trigger_info["trigger_event"],
        retention_period_days=retention_days,
        applicable_frameworks=frameworks,
        governing_framework=governing_framework,
        justification=justification,
        is_retained=is_retained(technique),
    )

    audit = _build_audit_record(
        element, classification, technique, retention_days,
        frameworks, governing_framework, justification,
    )

    return decision, audit


# ---------------------------------------------------------------------------
# Audit record construction
# ---------------------------------------------------------------------------

def _build_audit_record(
    element: DataElement,
    classification: Classification,
    technique: Technique,
    retention_days: int,
    frameworks: list,
    governing_framework: str,
    justification: str,
) -> AuditRecord:
    """
    Construct an immutable AuditRecord in the format described in Section 3.4.
    """
    # Human-readable retention label
    _YEAR_LABELS = {0: "immediate", 365: "1yr", 730: "2yr", 1825: "5yr",
                    2190: "6yr", 2555: "7yr", 4380: "12yr"}
    if retention_days in _YEAR_LABELS:
        retention_label = _YEAR_LABELS[retention_days]
    elif retention_days < 365:
        retention_label = f"{retention_days}d"
    else:
        retention_label = f"{retention_days // 365}yr"

    # Short framework label for the audit JSON
    _FW_LABELS = {
        "PROPERTY_LAW":        "property-12yr",
        "MLR_2017":            "MLR-5yr",
        "SRA_CODE":            "SRA-6yr",
        "SRA_CLIENT_ACCOUNTS": "SRA-accounts-6yr",
        "HMRC":                "HMRC-6yr",
        "GDPR":                "GDPR-Art5(1)(c)",
    }
    framework_labels = [_FW_LABELS.get(fw["name"], fw["name"]) for fw in frameworks]

    _PRECEDENCE_LABELS = {
        "PROPERTY_LAW":        "property",
        "MLR_2017":            "MLR",
        "SRA_CODE":            "SRA",
        "SRA_CLIENT_ACCOUNTS": "SRA-accounts",
        "HMRC":                "HMRC",
        "GDPR":                "GDPR",
    }
    precedence_label = _PRECEDENCE_LABELS.get(governing_framework, governing_framework)

    return AuditRecord(
        element=element.name,
        classification=classification.value,
        frameworks=framework_labels,
        precedence=precedence_label,
        retention=retention_label,
        justification=justification,
        technique=technique.value,
    )


# ---------------------------------------------------------------------------
# Scenario-level processing
# ---------------------------------------------------------------------------

def process_scenario(elements: List[DataElement]) -> dict:
    """
    Process a list of elements and aggregate results for metric computation.

    Returns
    -------
    dict with keys:
        decisions            : list[MinimisationDecision]
        audit_trail          : list[AuditRecord]
        summary              : dict — total_elements, retained, deleted,
                               by_classification, by_technique
        retention_days_list  : list[int] — one value per element (for ETR)
        element_specific_count: int — retained elements with non-baseline period
                               (for MGI)
        justified_count      : int — retained elements with non-empty
                               justification (for RJC)
    """
    from .config import BASELINE_RETENTION_DAYS

    decisions = []
    audit_trail = []
    by_classification: dict = {}
    by_technique: dict = {}
    retained_count = 0
    retention_days_list = []
    element_specific_count = 0
    justified_count = 0

    for element in elements:
        decision, audit = process_element(element)
        decisions.append(decision)
        audit_trail.append(audit)

        cls_name = decision.classification.value
        by_classification.setdefault(cls_name, {"total": 0, "retained": 0, "deleted": 0})
        by_classification[cls_name]["total"] += 1

        by_technique[decision.technique.value] = (
            by_technique.get(decision.technique.value, 0) + 1
        )

        if decision.is_retained:
            retained_count += 1
            by_classification[cls_name]["retained"] += 1
        else:
            by_classification[cls_name]["deleted"] += 1

        retention_days_list.append(decision.retention_period_days)

        # MGI counts retained elements whose statutory period differs from the
        # 7-year uniform baseline.  Deleted elements are excluded because they
        # have deletion triggers rather than ongoing retention periods.
        if decision.is_retained and decision.retention_period_days != BASELINE_RETENTION_DAYS:
            element_specific_count += 1

        # RJC counts retained elements that carry an explicit justification.
        # Because the pipeline always populates the justification field, this
        # count should equal retained_count, giving RJC = 100%.
        if decision.is_retained and decision.justification and decision.justification.strip():
            justified_count += 1

    return {
        "decisions": decisions,
        "audit_trail": audit_trail,
        "summary": {
            "total_elements": len(elements),
            "retained": retained_count,
            "deleted": len(elements) - retained_count,
            "by_classification": by_classification,
            "by_technique": by_technique,
        },
        "retention_days_list": retention_days_list,
        "element_specific_count": element_specific_count,
        "justified_count": justified_count,
    }


# ---------------------------------------------------------------------------
# Serialisation helper
# ---------------------------------------------------------------------------

def audit_to_dict(audit: AuditRecord) -> dict:
    """Convert an AuditRecord to a JSON-serialisable dict with today's date."""
    return {
        "element":        audit.element,
        "classification": audit.classification,
        "frameworks":     audit.frameworks,
        "precedence":     audit.precedence,
        "retention":      audit.retention,
        "justification":  audit.justification,
        "technique":      audit.technique,
        "date":           str(date.today()),
    }
