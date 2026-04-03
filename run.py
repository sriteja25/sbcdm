"""
run.py
------
Unified entry point for the SB-CDM framework evaluation.

The script loads one or both scenario Excel files, processes every element
through the rule engine, computes all four metrics, and writes JSON audit
trails to the output/ directory.

Complete and abandoned (edge-case) transactions use exactly the same pipeline.
The only difference is which elements are fed into process_scenario():

  - A complete transaction loads all steps from the workbook.
  - An abandoned transaction loads only the steps up to and including the
    stage at which the transaction stopped.

The runner detects which case applies by inspecting the highest stage present
in the loaded elements:

  completion or post_completion  →  "Complete transaction"
  anything earlier               →  "Abandoned at <stage>"

Usage
-----
  python run.py                                  # evaluate both scenario files
  python run.py --file data/purchase...xlsx      # single file
  python run.py --abandon-at pre_exchange        # survey/enquiry failure
  python run.py --abandon-at risk_assessment     # AML/KYC flag

Available stages
----------------
  initial_quote, instructions, conflict_check, risk_assessment,
  pre_exchange, exchange, completion, post_completion
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from sbcdm.config import STAGES, BASELINE_RETENTION_DAYS
from sbcdm.data_loader import load_scenario, load_scenario_info
from sbcdm.rule_engine import process_scenario, audit_to_dict
from sbcdm.metrics import compute_dvrr, compute_etr, compute_mgi, compute_rjc

# Stages that indicate a complete (non-abandoned) transaction
COMPLETION_STAGES = {"completion", "post_completion"}


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------

def detect_completion_status(elements: list) -> dict:
    """
    Inspect which stages have elements and determine whether the transaction
    completed or was abandoned mid-process.

    Returns:
        {
            "is_complete": bool,
            "last_stage": str,          # highest stage present
            "abandon_stage": str|None,  # None if complete
            "label": str                # human-readable description
        }
    """
    stages_present = {e.stage for e in elements}
    last_stage = max(stages_present, key=lambda s: STAGES.index(s))
    is_complete = last_stage in COMPLETION_STAGES

    if is_complete:
        return {
            "is_complete": True,
            "last_stage": last_stage,
            "abandon_stage": None,
            "label": "Complete transaction",
        }

    stage_labels = {
        "initial_quote": "initial quote stage",
        "instructions": "instructions stage",
        "conflict_check": "conflict check",
        "risk_assessment": "risk assessment (possible AML/KYC failure)",
        "pre_exchange": "pre-exchange (possible survey/enquiry failure)",
        "exchange": "exchange (abandoned post-exchange)",
    }
    label = stage_labels.get(last_stage, last_stage)

    return {
        "is_complete": False,
        "last_stage": last_stage,
        "abandon_stage": last_stage,
        "label": f"Abandoned at {label}",
    }


def filter_to_stage(elements: list, abandon_at: str) -> list:
    """Return only elements at or before the given stage."""
    cutoff = STAGES.index(abandon_at)
    return [e for e in elements if STAGES.index(e.stage) <= cutoff]


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def compute_metrics(results: dict) -> dict:
    total = results["summary"]["total_elements"]
    retained = results["summary"]["retained"]
    return {
        "dvrr": compute_dvrr(total, retained),
        "etr": compute_etr(results["retention_days_list"]),
        "mgi": compute_mgi(results["element_specific_count"], total),
        "rjc": compute_rjc(results["justified_count"], retained),
    }


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def print_scenario_results(label: str, status: dict, results: dict, metrics: dict) -> None:
    total = results["summary"]["total_elements"]
    retained = results["summary"]["retained"]
    deleted = results["summary"]["deleted"]
    by_cls = results["summary"]["by_classification"]
    by_tech = results["summary"]["by_technique"]

    edge_note = "" if status["is_complete"] else f"  [Edge case — {status['label']}]"
    print(f"\n{'='*65}")
    print(f"SCENARIO: {label}{edge_note}")
    print(f"{'='*65}")
    print(f"Status:             {status['label']}")
    print(f"Last stage:         {status['last_stage']}")
    print(f"Total Elements:     {total}")
    print(f"SB-CDM Retained:    {retained} ({retained/total*100:.0f}%)")
    print(f"Minimised/Deleted:  {deleted}")
    print()
    print(f"DVRR:  {metrics['dvrr']:.1f}%")
    print(f"ETR:   {metrics['etr']:.0f} days")
    print(f"MGI:   {metrics['mgi']:.1f}%")
    print(f"RJC:   {metrics['rjc']:.1f}%")

    print()
    print("Classification Breakdown:")
    for cls_name, counts in sorted(by_cls.items()):
        pct_min = counts["deleted"] / counts["total"] * 100 if counts["total"] else 0
        pct_ret = counts["retained"] / counts["total"] * 100 if counts["total"] else 0
        print(f"  {cls_name:<22} {counts['total']:>4} elements → "
              f"{pct_min:.0f}% minimised, {pct_ret:.0f}% retained")

    print()
    print("Technique Distribution:")
    for tech_name, count in sorted(by_tech.items(), key=lambda x: -x[1]):
        print(f"  {tech_name:<25} {count:>4}")


def save_audit_trail(audit_trail: list, filepath: str) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    records = [audit_to_dict(a) for a in audit_trail]
    with open(filepath, "w") as f:
        json.dump(records, f, indent=2)
    print(f"  Audit trail → {filepath} ({len(records)} records)")


def print_combined_table(scenarios: list) -> None:
    """scenarios: list of (label, results, metrics) tuples."""
    print(f"\n{'='*75}")
    print("COMBINED RESULTS")
    print(f"{'='*75}")
    print(f"{'Scenario':<22} {'Status':<12} {'Elem':>5} {'Ret':>5} {'DVRR':>7} "
          f"{'ETR':>9} {'MGI':>7} {'RJC':>7}")
    print("-" * 75)

    for label, status, results, metrics in scenarios:
        total = results["summary"]["total_elements"]
        retained = results["summary"]["retained"]
        kind = "complete" if status["is_complete"] else "abandoned"
        print(f"{label:<22} {kind:<12} {total:>5} {retained:>5} "
              f"{metrics['dvrr']:>6.1f}% {metrics['etr']:>8.0f}d "
              f"{metrics['mgi']:>6.1f}% {metrics['rjc']:>6.1f}%")


# ---------------------------------------------------------------------------
# Core runner
# ---------------------------------------------------------------------------

def run_scenario_file(filepath: str, scenario_type: str, abandon_at: str | None) -> tuple:
    """
    Load, optionally cap at a stage, detect completion status, run pipeline.

    Returns (label, status, results, metrics).
    """
    all_elements = load_scenario(filepath, scenario_type)

    # Apply abandon cutoff if requested
    if abandon_at:
        if abandon_at not in STAGES:
            raise ValueError(f"Unknown stage '{abandon_at}'. Choose from: {STAGES}")
        elements = filter_to_stage(all_elements, abandon_at)
    else:
        elements = all_elements

    status = detect_completion_status(elements)
    results = process_scenario(elements)
    metrics = compute_metrics(results)

    label = f"{scenario_type.capitalize()} ({abandon_at or 'full'})"
    return label, status, results, metrics


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="SB-CDM Framework Runner — processes conveyancing scenarios",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--file",
        help="Path to a single Excel scenario file (default: run both)",
    )
    parser.add_argument(
        "--abandon-at",
        dest="abandon_at",
        choices=STAGES,
        default=None,
        help="Simulate an abandoned transaction by capping elements at this stage",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        default=True,
        help="Save audit trails to output/ (default: on)",
    )
    parser.add_argument(
        "--no-audit",
        dest="audit",
        action="store_false",
        help="Skip saving audit trails",
    )
    args = parser.parse_args()

    print("SB-CDM Framework")
    if args.abandon_at:
        print(f"Mode: Edge-case simulation (abandon at '{args.abandon_at}')")
    else:
        print("Mode: Full evaluation")
    print("=" * 65)

    scenarios = []

    if args.file:
        # Single file — infer type from filename
        fname = os.path.basename(args.file).lower()
        scenario_type = "purchase" if "purchase" in fname else "sale"
        label, status, results, metrics = run_scenario_file(
            args.file, scenario_type, args.abandon_at
        )
        scenarios.append((label, status, results, metrics))
    else:
        # Both default files
        for filepath, scenario_type in [
            ("data/salescenariotemplate.xlsx", "sale"),
            ("data/purchasescenariotemplate.xlsx", "purchase"),
        ]:
            label, status, results, metrics = run_scenario_file(
                filepath, scenario_type, args.abandon_at
            )
            scenarios.append((label, status, results, metrics))

    # Print per-scenario results
    for label, status, results, metrics in scenarios:
        print_scenario_results(label, status, results, metrics)

    # Combined table
    print_combined_table(scenarios)

    # Save audit trails
    if args.audit:
        print()
        suffix = f"_{args.abandon_at}" if args.abandon_at else ""
        for label, status, results, metrics in scenarios:
            scenario_type = label.split()[0].lower()
            save_audit_trail(
                results["audit_trail"],
                f"output/{scenario_type}{suffix}_audit_trail.json",
            )


if __name__ == "__main__":
    main()
