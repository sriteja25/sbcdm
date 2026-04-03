import pandas as pd
from typing import List, Optional
from .models import DataElement
from .config import STEP_TO_STAGE

# Normalise classification strings from Excel
CLASSIFICATION_NORMALISE = {
    "transaction": "Purpose-Served",
    "trasnaction": "Purpose-Served",  # typo in sale Excel
    "purpose-served": "Purpose-Served",
    "legal-obligation": "Legal-Obligation",
    "verification": "Verification",
}


def _normalise_classification(raw: str) -> str:
    if pd.isna(raw):
        return ""
    return CLASSIFICATION_NORMALISE.get(str(raw).strip().lower(), str(raw).strip())


def load_scenario(filepath: str, scenario_type: str) -> List[DataElement]:
    """
    Load a scenario Excel file and return a list of DataElement objects.

    Args:
        filepath: Path to .xlsx file
        scenario_type: "sale" or "purchase"

    Returns:
        List of DataElement objects with all Excel data preserved
    """
    elements: List[DataElement] = []
    row_idx = 0

    for step in range(1, 11):
        sheet_name = f"Step {step}"
        try:
            df = pd.read_excel(filepath, sheet_name=sheet_name)
        except Exception:
            continue

        if df.empty:
            continue

        stage = STEP_TO_STAGE.get(step, "post_completion")

        for _, row in df.iterrows():
            data_element = row.get("Data Element", None)
            classification_raw = row.get("Classification", None)

            # Skip section headers: rows where Classification is NaN
            if pd.isna(classification_raw):
                continue
            # Also skip rows where Data Element is NaN
            if pd.isna(data_element):
                continue

            classification_norm = _normalise_classification(str(classification_raw))

            element = DataElement(
                id=f"{scenario_type}_step{step}_{row_idx:03d}",
                name=str(data_element).strip(),
                purpose=str(row.get("Purpose", "")).strip() if not pd.isna(row.get("Purpose", "")) else "",
                step=step,
                stage=stage,
                classification_from_excel=classification_norm,
                action_from_excel=str(row.get("Minimization Action", "")).strip() if not pd.isna(row.get("Minimization Action", "")) else "",
                trigger_from_excel=str(row.get("Trigger", "")).strip() if not pd.isna(row.get("Trigger", "")) else "",
                retention_from_excel=str(row.get("Retention Period", "")).strip() if not pd.isna(row.get("Retention Period", "")) else "",
                justification_from_excel=str(row.get("Regulatory Justification", "")).strip() if not pd.isna(row.get("Regulatory Justification", "")) else "",
            )
            elements.append(element)
            row_idx += 1

    return elements


def load_scenario_info(filepath: str) -> dict:
    """Read Scenario Info sheet and return metadata as dict."""
    try:
        df = pd.read_excel(filepath, sheet_name="Scenario Info")
        info = {}
        for _, row in df.iterrows():
            field_name = row.get("Field Name", None)
            value = row.get("Value", None)
            if not pd.isna(field_name):
                info[str(field_name).strip()] = value if not pd.isna(value) else None
        return info
    except Exception:
        return {}
