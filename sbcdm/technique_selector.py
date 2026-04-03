from .models import DataElement, Technique

# Map normalised lower-case strings to Technique enum
_TECHNIQUE_MAP = {
    "delete": Technique.DELETE,
    "partial delete": Technique.PARTIAL_DELETE,
    "partial_delete": Technique.PARTIAL_DELETE,
    "partial delete + archive": Technique.PARTIAL_DELETE,
    "pseudonymize": Technique.PSEUDONYMIZE,
    "pseudonymize + archive": Technique.ENCRYPTED_ARCHIVE,
    "reduction": Technique.REDUCTION,
    "minimize": Technique.REDUCTION,
    "minimise": Technique.REDUCTION,
    "encrypted archive": Technique.ENCRYPTED_ARCHIVE,
    "encrypted_archive": Technique.ENCRYPTED_ARCHIVE,
    "retain": Technique.RETAIN,
    "retain summary": Technique.RETAIN,
    "retain (summary)": Technique.RETAIN,
    "hash_retain": Technique.HASH_RETAIN,
    "anonymize": Technique.PSEUDONYMIZE,
    "anonymise": Technique.PSEUDONYMIZE,
}

# Uppercase aliases
for _k, _v in list(_TECHNIQUE_MAP.items()):
    _TECHNIQUE_MAP[_k.upper()] = _v

# Techniques that mean the element is DELETED/minimised
DELETED_TECHNIQUES = {Technique.DELETE, Technique.PARTIAL_DELETE, Technique.REDUCTION}

# Techniques that mean the element is RETAINED
RETAINED_TECHNIQUES = {
    Technique.RETAIN,
    Technique.ENCRYPTED_ARCHIVE,
    Technique.PSEUDONYMIZE,
    Technique.HASH_RETAIN,
}


def get_technique(element: DataElement) -> Technique:
    """
    Normalise the minimisation action from Excel into a Technique enum.
    Falls back to RETAIN if the value cannot be parsed.
    """
    raw = element.action_from_excel.strip() if element.action_from_excel else ""
    raw_lower = raw.lower().strip()

    technique = _TECHNIQUE_MAP.get(raw_lower)
    if technique is not None:
        return technique

    # Try uppercase lookup
    technique = _TECHNIQUE_MAP.get(raw.upper().strip())
    if technique is not None:
        return technique

    # Partial matching for compound strings
    if "partial delete" in raw_lower:
        return Technique.PARTIAL_DELETE
    if "encrypted" in raw_lower or "archive" in raw_lower:
        return Technique.ENCRYPTED_ARCHIVE
    if "pseudonymize" in raw_lower or "anonymize" in raw_lower:
        return Technique.PSEUDONYMIZE
    if "delete" in raw_lower:
        return Technique.DELETE
    if "reduction" in raw_lower or "minimize" in raw_lower or "minimise" in raw_lower:
        return Technique.REDUCTION
    if "hash" in raw_lower:
        return Technique.HASH_RETAIN
    if "retain" in raw_lower:
        return Technique.RETAIN

    return Technique.RETAIN


def is_retained(technique: Technique) -> bool:
    """
    Return True if the technique means the element stays in the system.
    DELETE, PARTIAL_DELETE, REDUCTION → not retained.
    RETAIN, ENCRYPTED_ARCHIVE, PSEUDONYMIZE, HASH_RETAIN → retained.
    """
    return technique in RETAINED_TECHNIQUES
