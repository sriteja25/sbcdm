"""
technique_selector.py
---------------------
Normalises the free-text "Minimization Action" column from the scenario Excel
into the Technique enum used throughout the framework.

The spreadsheet contains roughly 15 distinct technique strings, including
compound forms such as "Pseudonymize + Archive" and casing variants.  The
normalisation table below maps all observed variants to their canonical enum
values.

Retained vs deleted
-------------------
The is_retained() helper encodes the definition used for DVRR calculation:
an element is considered "retained" if it remains in the system in any form
after minimisation.  Specifically:

  Retained  : RETAIN, ENCRYPTED_ARCHIVE, PSEUDONYMIZE, HASH_RETAIN
  Not retained : DELETE, PARTIAL_DELETE, REDUCTION

PARTIAL_DELETE counts as "not retained" because the primary data is removed
even though structural metadata may be kept.  This definition is what makes
the DVRR figures in Table 2 consistent with the paper's reported values.
"""

from .models import DataElement, Technique


# ---------------------------------------------------------------------------
# Normalisation table
# ---------------------------------------------------------------------------

_TECHNIQUE_MAP: dict[str, Technique] = {
    "delete":                   Technique.DELETE,
    "partial delete":           Technique.PARTIAL_DELETE,
    "partial_delete":           Technique.PARTIAL_DELETE,
    "partial delete + archive": Technique.PARTIAL_DELETE,
    "pseudonymize":             Technique.PSEUDONYMIZE,
    "pseudonymize + archive":   Technique.ENCRYPTED_ARCHIVE,
    "reduction":                Technique.REDUCTION,
    "minimize":                 Technique.REDUCTION,
    "minimise":                 Technique.REDUCTION,
    "encrypted archive":        Technique.ENCRYPTED_ARCHIVE,
    "encrypted_archive":        Technique.ENCRYPTED_ARCHIVE,
    "retain":                   Technique.RETAIN,
    "retain summary":           Technique.RETAIN,
    "retain (summary)":         Technique.RETAIN,
    "hash_retain":              Technique.HASH_RETAIN,
    "anonymize":                Technique.PSEUDONYMIZE,
    "anonymise":                Technique.PSEUDONYMIZE,
}

# Add upper-case versions so that fully-capitalised Excel values (e.g. "DELETE")
# are handled without separate branches in get_technique().
for _k, _v in list(_TECHNIQUE_MAP.items()):
    _TECHNIQUE_MAP[_k.upper()] = _v


# ---------------------------------------------------------------------------
# Sets used for the retained / not-retained decision
# ---------------------------------------------------------------------------

DELETED_TECHNIQUES = {
    Technique.DELETE,
    Technique.PARTIAL_DELETE,
    Technique.REDUCTION,
}

RETAINED_TECHNIQUES = {
    Technique.RETAIN,
    Technique.ENCRYPTED_ARCHIVE,
    Technique.PSEUDONYMIZE,
    Technique.HASH_RETAIN,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_technique(element: DataElement) -> Technique:
    """
    Return the normalised Technique for an element based on its Excel action.

    The lookup tries an exact match on the lower-cased string first, then an
    upper-cased exact match, then a series of substring checks for compound
    strings that were not covered by the table.  Falls back to RETAIN if
    nothing matches.
    """
    raw = element.action_from_excel.strip() if element.action_from_excel else ""
    raw_lower = raw.lower().strip()

    result = _TECHNIQUE_MAP.get(raw_lower)
    if result is not None:
        return result

    result = _TECHNIQUE_MAP.get(raw.upper().strip())
    if result is not None:
        return result

    # Substring fallback for compound or unusual strings.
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

    Used by process_scenario() to count retained elements for DVRR and RJC.
    """
    return technique in RETAINED_TECHNIQUES
