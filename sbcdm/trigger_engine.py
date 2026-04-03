import re
from .models import DataElement


def evaluate_triggers(element: DataElement) -> dict:
    """
    Parse the trigger from Excel and return structured trigger info.

    Returns:
        {
            "has_trigger": bool,        # False only for "Never"
            "trigger_type": str,        # completion/validation/legal/time_based
            "trigger_event": str,       # The event name
            "grace_period_days": int    # Additional days after trigger
        }
    """
    raw = element.trigger_from_excel.strip() if element.trigger_from_excel else ""
    raw_lower = raw.lower()

    # "Never" — no trigger fires, long-term retention
    if raw_lower == "never":
        return {
            "has_trigger": False,
            "trigger_type": "none",
            "trigger_event": "Never",
            "grace_period_days": 0,
        }

    # Determine grace period from trigger string
    grace = _parse_grace_period(raw)

    # Determine trigger type and event
    if raw_lower in ("immediate", "after use", "active session end", "session end"):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": 0,
        }

    if any(kw in raw_lower for kw in ("file setup", "file setup complete", "check complete")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    if raw_lower == "exchange":
        return {
            "has_trigger": True,
            "trigger_type": "legal",
            "trigger_event": "Exchange",
            "grace_period_days": grace,
        }

    if raw_lower == "completion":
        return {
            "has_trigger": True,
            "trigger_type": "legal",
            "trigger_event": "Completion",
            "grace_period_days": grace,
        }

    if any(kw in raw_lower for kw in ("post-completion", "post completion")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    if any(kw in raw_lower for kw in ("closed", "file closing")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    if "risk assessment" in raw_lower:
        return {
            "has_trigger": True,
            "trigger_type": "validation",
            "trigger_event": "Risk Assessment",
            "grace_period_days": grace,
        }

    if any(kw in raw_lower for kw in ("registration complete", "registration complete")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    if any(kw in raw_lower for kw in ("sdlt complete", "sdlt submission")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    # Time-based trigger (contains "+")
    if "+" in raw:
        return {
            "has_trigger": True,
            "trigger_type": "time_based",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    # Default: treat as completion trigger
    return {
        "has_trigger": True,
        "trigger_type": "completion",
        "trigger_event": raw,
        "grace_period_days": grace,
    }


def _parse_grace_period(trigger_str: str) -> int:
    """Extract grace period in days from a trigger string."""
    s = trigger_str.lower()

    # Match patterns like "+ 14 days", "+ 90 days", "+30 days"
    match = re.search(r'\+\s*(\d+)\s*days?', s)
    if match:
        return int(match.group(1))

    # Match "6 months"
    match = re.search(r'\+\s*(\d+)\s*months?', s)
    if match:
        return int(match.group(1)) * 30

    # Match "1 year", "2 years"
    match = re.search(r'\+\s*(\d+)\s*years?', s)
    if match:
        return int(match.group(1)) * 365

    return 0
