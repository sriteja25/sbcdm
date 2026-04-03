import json
from datetime import date, timedelta
from typing import List, Tuple

from .models import DataElement, MinimisationDecision, AuditRecord, Classification, Technique
from .classification_engine import get_excel_classification
from .trigger_engine import evaluate_triggers
from .precedence_resolver import resolve_precedence, parse_retention_days
from .technique_selector import get_technique, is_retained


def process_element(element: DataElement) -> Tuple[MinimisationDecision, AuditRecord]:
    """
    Algorithm 1: Rule Engine Decision Flow.

    Uses Excel ground truth for classification, trigger, and technique.
    Validates the pipeline and generates audit records.

    Returns:
        (MinimisationDecision, AuditRecord)
    """
    # 1. Get classification from Excel (ground truth)
    classification = get_excel_classification(element)

    # 2. Evaluate trigger
    trigger_info = evaluate_triggers(element)

    # 3. Get technique from Excel (normalised)
    technique = get_technique(element)

    # 4. Resolve precedence / retention
    if classification in (Classification.LEGAL_OBLIGATION, Classification.VERIFICATION):
        precedence = resolve_precedence(element)
        # Use the Excel retention as the authoritative days if it's more specific
        excel_days = parse_retention_days(element.retention_from_excel)
        if excel_days > 0:
            retention_days = excel_days
        else:
            retention_days = precedence["retention_period_days"]
        governing_framework = precedence["governing_framework"]
        justification = element.justification_from_excel or precedence["justification"]
        frameworks = precedence["frameworks"]
    else:
        # Purpose-Served: short retention from Excel
        retention_days = parse_retention_days(element.retention_from_excel)
        governing_framework = "GDPR"
        justification = element.justification_from_excel or "GDPR Art 5(1)(c) - purpose limitation"
        frameworks = [{"name": "GDPR", "days": 365, "justification": "GDPR Art 5(1)(c)"}]

    # 5. Build decision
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

    # 6. Generate audit record
    audit = generate_audit_record(element, classification, technique, retention_days,
                                  frameworks, governing_framework, justification)

    return decision, audit


def generate_audit_record(
    element: DataElement,
    classification: Classification,
    technique: Technique,
    retention_days: int,
    frameworks: list,
    governing_framework: str,
    justification: str,
) -> AuditRecord:
    """
    Generate an immutable audit record matching Section 3.4 format.
    """
    # Retention label
    if retention_days == 0:
        retention_label = "immediate"
    elif retention_days <= 14:
        retention_label = f"{retention_days}d"
    elif retention_days < 365:
        retention_label = f"{retention_days}d"
    elif retention_days < 730:
        retention_label = "1yr"
    elif retention_days < 1095:
        retention_label = "2yr"
    elif retention_days < 1825:
        retention_label = f"{retention_days // 365}yr"
    elif retention_days == 1825:
        retention_label = "5yr"
    elif retention_days < 2190:
        retention_label = f"{retention_days // 365}yr"
    elif retention_days == 2190:
        retention_label = "6yr"
    elif retention_days == 2555:
        retention_label = "7yr"
    elif retention_days == 4380:
        retention_label = "12yr"
    else:
        years = retention_days // 365
        retention_label = f"{years}yr"

    # Framework labels (e.g., "property-12yr", "SRA-6yr", "GDPR-6(1)(c)")
    framework_labels = []
    fw_label_map = {
        "PROPERTY_LAW": "property-12yr",
        "MLR_2017": "MLR-5yr",
        "SRA_CODE": "SRA-6yr",
        "SRA_CLIENT_ACCOUNTS": "SRA-accounts-6yr",
        "HMRC": "HMRC-6yr",
        "GDPR": "GDPR-Art5(1)(c)",
    }
    for fw in frameworks:
        label = fw_label_map.get(fw["name"], fw["name"])
        framework_labels.append(label)

    precedence_label_map = {
        "PROPERTY_LAW": "property",
        "MLR_2017": "MLR",
        "SRA_CODE": "SRA",
        "SRA_CLIENT_ACCOUNTS": "SRA-accounts",
        "HMRC": "HMRC",
        "GDPR": "GDPR",
    }
    precedence_label = precedence_label_map.get(governing_framework, governing_framework)

    return AuditRecord(
        element=element.name,
        classification=classification.value,
        frameworks=framework_labels,
        precedence=precedence_label,
        retention=retention_label,
        justification=justification,
        technique=technique.value,
    )


def process_scenario(elements: List[DataElement]) -> dict:
    """
    Process all elements in a scenario through the rule engine.

    Returns:
        {
            "decisions": [...],
            "audit_trail": [...],
            "summary": {...},
            "retention_days_list": [...],
            "element_specific_count": int,
            "justified_count": int,
        }
    """
    from .config import BASELINE_RETENTION_DAYS

    decisions = []
    audit_trail = []
    by_classification = {}
    by_technique = {}
    retained_count = 0
    retention_days_list = []
    element_specific_count = 0
    justified_count = 0

    for element in elements:
        decision, audit = process_element(element)
        decisions.append(decision)
        audit_trail.append(audit)

        # Summary counters
        cls_name = decision.classification.value
        by_classification[cls_name] = by_classification.get(cls_name, {"total": 0, "retained": 0, "deleted": 0})
        by_classification[cls_name]["total"] += 1

        tech_name = decision.technique.value
        by_technique[tech_name] = by_technique.get(tech_name, 0) + 1

        if decision.is_retained:
            retained_count += 1
            by_classification[cls_name]["retained"] += 1
        else:
            by_classification[cls_name]["deleted"] += 1

        # Retention days for ETR
        retention_days_list.append(decision.retention_period_days)

        # MGI: element-specific if RETAINED with a period different from the 7yr baseline.
        # Deleted elements have deletion triggers, not retention periods, so they
        # are excluded from the element-specific count.
        if decision.is_retained and decision.retention_period_days != BASELINE_RETENTION_DAYS:
            element_specific_count += 1

        # RJC: count only retained elements with justification
        if decision.is_retained and decision.justification and decision.justification.strip():
            justified_count += 1

    total = len(elements)
    deleted_count = total - retained_count

    return {
        "decisions": decisions,
        "audit_trail": audit_trail,
        "summary": {
            "total_elements": total,
            "retained": retained_count,
            "deleted": deleted_count,
            "by_classification": by_classification,
            "by_technique": by_technique,
        },
        "retention_days_list": retention_days_list,
        "element_specific_count": element_specific_count,
        "justified_count": justified_count,
    }


def audit_to_dict(audit: AuditRecord) -> dict:
    """Convert AuditRecord to JSON-serialisable dict."""
    return {
        "element": audit.element,
        "classification": audit.classification,
        "frameworks": audit.frameworks,
        "precedence": audit.precedence,
        "retention": audit.retention,
        "justification": audit.justification,
        "technique": audit.technique,
        "date": str(date.today()),
    }
