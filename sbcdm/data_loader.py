"""
data_loader.py
--------------
Loads conveyancing scenario data from the Excel template files and converts
each valid row into a DataElement object.

Sheet structure expected
------------------------
Each workbook contains sheets named "Step 1" through "Step 10" plus a
"Scenario Info" metadata sheet.  Every Step sheet has the following columns:

    Data Element | Purpose | Classification | Minimization Action |
    Trigger | Retention Period | Regulatory Justification

Rows where the Classification cell is empty are section headers (e.g.
"AML/KYC Verification Data") inserted for readability in the spreadsheet;
these are skipped.  Rows where the Data Element cell is also empty are
skipped on the same basis.

Classification normalisation
----------------------------
The sale scenario template contains two spelling variants for the same
category — "Transaction" and "Trasnaction" (a persistent typo).  Both are
normalised to the canonical "Purpose-Served" value so the rest of the
framework can use a consistent vocabulary.
"""

import pandas as pd
from typing import List

from .models import DataElement
from .config import STEP_TO_STAGE


# Maps every classification string found in the wild to its canonical form.
# Keys are lower-cased for case-insensitive matching.
_CLASSIFICATION_NORMALISE = {
    "transaction":     "Purpose-Served",
    "trasnaction":     "Purpose-Served",   # typo present in sale template
    "purpose-served":  "Purpose-Served",
    "legal-obligation": "Legal-Obligation",
    "verification":    "Verification",
}


def _normalise_classification(raw: str) -> str:
    """Return the canonical classification string for a raw Excel value."""
    if pd.isna(raw):
        return ""
    return _CLASSIFICATION_NORMALISE.get(str(raw).strip().lower(), str(raw).strip())


def _safe_str(value) -> str:
    """Return a clean string for a cell value, or empty string if null."""
    if pd.isna(value):
        return ""
    return str(value).strip()


def load_scenario(filepath: str, scenario_type: str) -> List[DataElement]:
    """
    Load a scenario Excel file and return one DataElement per valid data row.

    Parameters
    ----------
    filepath : str
        Absolute or relative path to the .xlsx workbook.
    scenario_type : str
        Short label for the transaction type — "sale" or "purchase".
        Used as a prefix in element IDs (e.g. "purchase_step2_003").

    Returns
    -------
    List[DataElement]
        Elements in sheet / row order.  Section header rows and blank rows
        are excluded.  Steps with no valid rows (e.g. Steps 9–10 in the
        purchase workbook) produce no elements.
    """
    elements: List[DataElement] = []
    row_idx = 0

    for step in range(1, 11):
        try:
            df = pd.read_excel(filepath, sheet_name=f"Step {step}")
        except Exception:
            # Sheet may not exist or may be blank — silently skip.
            continue

        if df.empty:
            continue

        stage = STEP_TO_STAGE.get(step, "post_completion")

        for _, row in df.iterrows():
            data_element_raw = row.get("Data Element", None)
            classification_raw = row.get("Classification", None)

            # Skip section headers — identified by an empty Classification cell.
            if pd.isna(classification_raw):
                continue
            # Also skip rows where the element name itself is missing.
            if pd.isna(data_element_raw):
                continue

            element = DataElement(
                id=f"{scenario_type}_step{step}_{row_idx:03d}",
                name=str(data_element_raw).strip(),
                purpose=_safe_str(row.get("Purpose", "")),
                step=step,
                stage=stage,
                classification_from_excel=_normalise_classification(str(classification_raw)),
                action_from_excel=_safe_str(row.get("Minimization Action", "")),
                trigger_from_excel=_safe_str(row.get("Trigger", "")),
                retention_from_excel=_safe_str(row.get("Retention Period", "")),
                justification_from_excel=_safe_str(row.get("Regulatory Justification", "")),
            )
            elements.append(element)
            row_idx += 1

    return elements


def load_scenario_info(filepath: str) -> dict:
    """
    Read the "Scenario Info" sheet and return its key-value pairs as a dict.

    Returns an empty dict if the sheet is absent or cannot be read.
    """
    try:
        df = pd.read_excel(filepath, sheet_name="Scenario Info")
        info = {}
        for _, row in df.iterrows():
            field_name = row.get("Field Name", None)
            value = row.get("Value", None)
            if not pd.isna(field_name):
                info[str(field_name).strip()] = None if pd.isna(value) else value
        return info
    except Exception:
        return {}
