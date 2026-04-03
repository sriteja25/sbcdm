"""
trigger_engine.py
-----------------
Implements trigger evaluation from Algorithm 1 (line 2).

A trigger is the event that causes minimisation to begin for a given element.
The scenario Excel encodes triggers as free-text strings (e.g. "Exchange + 30
days", "Active session end", "Never").  This module parses those strings into
a structured dict used by the rest of the pipeline.

Trigger categories
------------------
  completion   — purpose fulfilled (session end, forms submitted, file closed)
  validation   — post-verification event (risk assessment complete, ID checked)
  legal        — binding legal event (exchange of contracts, completion)
  time_based   — a fixed period after another event (e.g. "Exchange + 90 days")
  none         — element has no trigger ("Never"); it is kept indefinitely
                 under its governing statutory framework

Grace periods
-------------
Many trigger strings include an additional cooling-off window expressed as
"+ N days", "+ N months", or "+ N years".  _parse_grace_period() extracts
this value so the caller can add it to the base trigger date.
"""

import re
from .models import DataElement


def evaluate_triggers(element: DataElement) -> dict:
    """
    Parse the trigger string from the scenario Excel into structured trigger info.

    Parameters
    ----------
    element : DataElement
        The element whose trigger_from_excel field will be parsed.

    Returns
    -------
    dict with keys:
        has_trigger      : bool — False only when the trigger is "Never"
        trigger_type     : str  — one of: completion, validation, legal,
                                         time_based, none
        trigger_event    : str  — the original event name (or "Never")
        grace_period_days: int  — additional days to wait after the event fires
    """
    raw = element.trigger_from_excel.strip() if element.trigger_from_excel else ""
    raw_lower = raw.lower()

    # "Never" means the element is governed purely by its statutory retention
    # period and there is no event that would trigger early deletion.
    if raw_lower == "never":
        return {
            "has_trigger": False,
            "trigger_type": "none",
            "trigger_event": "Never",
            "grace_period_days": 0,
        }

    grace = _parse_grace_period(raw)

    # Immediate / session-scoped triggers — no grace period needed.
    if raw_lower in ("immediate", "after use", "active session end", "session end"):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": 0,
        }

    # File setup and check-completion triggers.
    if any(kw in raw_lower for kw in ("file setup", "file setup complete", "check complete")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    # Legal events — exchange and completion are binding milestones.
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

    # Post-completion and file-closing events.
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

    # Validation trigger — fired once the risk assessment is recorded.
    if "risk assessment" in raw_lower:
        return {
            "has_trigger": True,
            "trigger_type": "validation",
            "trigger_event": "Risk Assessment",
            "grace_period_days": grace,
        }

    # Land Registry registration triggers.
    if "registration complete" in raw_lower:
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    # SDLT submission triggers.
    if any(kw in raw_lower for kw in ("sdlt complete", "sdlt submission")):
        return {
            "has_trigger": True,
            "trigger_type": "completion",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    # Any trigger that includes "+" is treated as a time-based offset from
    # some preceding event (the event name is preserved verbatim).
    if "+" in raw:
        return {
            "has_trigger": True,
            "trigger_type": "time_based",
            "trigger_event": raw,
            "grace_period_days": grace,
        }

    # Catch-all — treat unrecognised strings as a generic completion trigger.
    return {
        "has_trigger": True,
        "trigger_type": "completion",
        "trigger_event": raw,
        "grace_period_days": grace,
    }


def _parse_grace_period(trigger_str: str) -> int:
    """
    Extract the grace-period offset (in days) from a trigger string.

    Handles three formats:
      "+ N days"   — returned directly
      "+ N months" — multiplied by 30
      "+ N years"  — multiplied by 365

    Returns 0 if no offset is present.
    """
    s = trigger_str.lower()

    match = re.search(r'\+\s*(\d+)\s*days?', s)
    if match:
        return int(match.group(1))

    match = re.search(r'\+\s*(\d+)\s*months?', s)
    if match:
        return int(match.group(1)) * 30

    match = re.search(r'\+\s*(\d+)\s*years?', s)
    if match:
        return int(match.group(1)) * 365

    return 0
