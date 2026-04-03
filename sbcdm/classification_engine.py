from .models import DataElement, Classification

# Keywords for Legal-Obligation classification (case-insensitive)
LEGAL_OBLIGATION_KEYWORDS = [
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

# Keywords for Verification classification
VERIFICATION_KEYWORDS = [
    "client identification", "id document", "passport", "driving licence",
    "proof of address", "source of funds", "bank statement", "sof", "kyc",
    "verification", "digital signature", "consent record", "identity",
    "client data - id",
]

# Keywords for Purpose-Served classification
PURPOSE_SERVED_KEYWORDS = [
    "session", "otp", "reminder", "form step", "form tracking", "draft",
    "preliminary", "access data", "diary", "checklist", "coordination",
    "notification", "search ordering", "tracking", "email", "phone",
    "supervisor", "branch", "department", "target date", "file setup",
    "chain status", "estimated", "key collection", "quote", "enquir",
    "valuation report", "survey", "pre-exchange checklist", "authority draft",
    "insurance start", "routine", "worksheet",
]


def classify_element(element: DataElement) -> Classification:
    """
    Classify using keyword matching (Algorithm 1, line 6).
    Normalises: 'Transaction' and 'Trasnaction' both map to Purpose-Served.

    CRITICAL DEFAULT: If no keyword matches, classify as Legal-Obligation.
    """
    name_lower = element.name.lower()

    # Check Verification first (more specific)
    for kw in VERIFICATION_KEYWORDS:
        if kw in name_lower:
            return Classification.VERIFICATION

    # Check Legal-Obligation
    for kw in LEGAL_OBLIGATION_KEYWORDS:
        if kw in name_lower:
            return Classification.LEGAL_OBLIGATION

    # Check Purpose-Served
    for kw in PURPOSE_SERVED_KEYWORDS:
        if kw in name_lower:
            return Classification.PURPOSE_SERVED

    # Default: Legal-Obligation (Section 5.2)
    return Classification.LEGAL_OBLIGATION


def get_excel_classification(element: DataElement) -> Classification:
    """
    Get classification directly from Excel (ground truth for POC evaluation).
    """
    raw = element.classification_from_excel.strip()
    mapping = {
        "Purpose-Served": Classification.PURPOSE_SERVED,
        "Legal-Obligation": Classification.LEGAL_OBLIGATION,
        "Verification": Classification.VERIFICATION,
    }
    result = mapping.get(raw)
    if result is None:
        # Fallback to keyword-based with Legal-Obligation default
        return classify_element(element)
    return result


def compare_classifications(element: DataElement) -> dict:
    """
    Compare automated keyword classification with Excel ground truth.

    Returns:
        {
            "excel": Classification,
            "automated": Classification,
            "match": bool
        }
    """
    excel_cls = get_excel_classification(element)
    auto_cls = classify_element(element)
    return {
        "excel": excel_cls,
        "automated": auto_cls,
        "match": excel_cls == auto_cls,
    }
