"""
classification_engine.py
------------------------
Implements the data classification step from Algorithm 1 (line 6).

Each element is placed into one of three categories defined in Table 1 of the
paper.  Two classification paths are provided:

  get_excel_classification()  — uses the ground-truth label recorded in the
                                scenario Excel (used during the POC evaluation).

  classify_element()          — automated keyword matching against the element
                                name; intended to demonstrate how classification
                                would work in a production system without
                                manually labelled data.

Keyword matching logic
----------------------
Verification keywords are tested first because they are more specific than the
Legal-Obligation keywords (e.g. "source of funds" would otherwise match the
Legal-Obligation list via "funds").  If no keywords match, the element defaults
to Legal-Obligation — a deliberately conservative choice described in
Section 5.2 of the paper: ambiguous elements stay in the system until a
practitioner reviews them.
"""

from .models import DataElement, Classification


# ---------------------------------------------------------------------------
# Keyword lists (case-insensitive substring matching)
# ---------------------------------------------------------------------------

# Elements whose name contains any of these strings are classified as
# Legal-Obligation.  The list covers the terminology encountered across both
# the sale and purchase scenario templates.
_LEGAL_OBLIGATION_KEYWORDS = [
    "contract", "deed", "mortgage", "exchange memorandum", "completion statement",
    "sdlt", "ltt", "tax", "hmrc", "accounts", "bill", "invoice", "interest calculation",
    "instruction letter", "client file", "correspondence", "matter reference",
    "risk assessment", "conflict check", "purchase price", "sale price",
    "financial settlement", "funds received", "funds paid", "land registry",
    "title", "signed", "executed", "completion date", "exchange date",
    "risk score", "risk rating", "risk factor", "pep", "sanctions", "adverse media",
    "aml", "edd", "enhanced due diligence", "property address", "matter type",
    "client risk", "fee earner", "authorization", "deposit", "balance",
    "compliance check", "undertaking", "charge reference", "registration date",
    "official copies", "disbursement", "transfer deed", "legal charge",
    "exchange formula", "exchange time", "completion handler",
    "audit log", "lender authority signature",
]

# Elements whose name contains any of these strings are classified as
# Verification.  This list is checked before Legal-Obligation.
_VERIFICATION_KEYWORDS = [
    "client identification", "id document", "passport", "driving licence",
    "proof of address", "source of funds", "bank statement", "sof", "kyc",
    "verification", "digital signature", "consent record", "identity",
    "client data - id",
]

# Elements whose name contains any of these strings are classified as
# Purpose-Served.  Only reached if neither Verification nor Legal-Obligation
# keywords matched.
_PURPOSE_SERVED_KEYWORDS = [
    "session", "otp", "reminder", "form step", "form tracking", "draft",
    "preliminary", "access data", "diary", "checklist", "coordination",
    "notification", "search ordering", "tracking", "email", "phone",
    "supervisor", "branch", "department", "target date", "file setup",
    "chain status", "estimated", "key collection", "quote", "enquir",
    "valuation report", "survey", "pre-exchange checklist", "authority draft",
    "insurance start", "routine", "worksheet",
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def classify_element(element: DataElement) -> Classification:
    """
    Classify an element using keyword matching against its name.

    Precedence: Verification → Legal-Obligation → Purpose-Served → default.
    The default is Legal-Obligation (conservative — see Section 5.2).
    """
    name_lower = element.name.lower()

    for kw in _VERIFICATION_KEYWORDS:
        if kw in name_lower:
            return Classification.VERIFICATION

    for kw in _LEGAL_OBLIGATION_KEYWORDS:
        if kw in name_lower:
            return Classification.LEGAL_OBLIGATION

    for kw in _PURPOSE_SERVED_KEYWORDS:
        if kw in name_lower:
            return Classification.PURPOSE_SERVED

    # Conservative default — flag for practitioner review
    return Classification.LEGAL_OBLIGATION


def get_excel_classification(element: DataElement) -> Classification:
    """
    Return the classification recorded in the Excel scenario template.

    This is the ground-truth path used during the POC evaluation.  If the
    Excel value cannot be mapped (e.g. an unrecognised string slipped through
    normalisation), the function falls back to keyword-based classification
    rather than raising an error.
    """
    raw = element.classification_from_excel.strip()
    mapping = {
        "Purpose-Served":  Classification.PURPOSE_SERVED,
        "Legal-Obligation": Classification.LEGAL_OBLIGATION,
        "Verification":    Classification.VERIFICATION,
    }
    result = mapping.get(raw)
    if result is None:
        return classify_element(element)
    return result


def compare_classifications(element: DataElement) -> dict:
    """
    Compare the automated keyword classification against the Excel ground truth.

    Useful for evaluating how well the keyword lists generalise to new data.

    Returns
    -------
    dict with keys:
        excel     : Classification  — ground-truth label from the spreadsheet
        automated : Classification  — label produced by keyword matching
        match     : bool            — True if both labels agree
    """
    excel_cls = get_excel_classification(element)
    auto_cls = classify_element(element)
    return {
        "excel": excel_cls,
        "automated": auto_cls,
        "match": excel_cls == auto_cls,
    }
