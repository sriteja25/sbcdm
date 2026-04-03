from typing import List


def compute_dvrr(total_elements: int, retained_elements: int) -> float:
    """
    Data Volume Reduction Ratio (DVRR)
    Formula: DVRR = (|E_baseline| - |E_SB-CDM|) / |E_baseline| × 100%

    "Retained" means technique is NOT Delete/Partial_Delete/Reduction.

    Expected (Table 2):
        Purchase: (171 - 100) / 171 = 41.5% ≈ 42%
    """
    if total_elements == 0:
        return 0.0
    return ((total_elements - retained_elements) / total_elements) * 100


def compute_etr(retention_days_list: List[int], baseline_days: int = 2555) -> float:
    """
    Exposure Time Reduction (ETR)
    Formula: ETR = (1/|E|) × Σ max(0, T_baseline_i - T_SBCDM_i)

    T_baseline_i = 2555 days (7-year uniform retention)
    T_SBCDM_i = element's SB-CDM retention period in days

    Contributions are floored at 0: elements with retention longer than the
    baseline (e.g., 12-year property-law elements) do not produce negative
    reductions — the baseline is the comparison point, not a ceiling.

    Expected (Table 2):
        Sale: 1,167 days
        Purchase: 1,110 days
        Average: 1,139 days
    """
    if not retention_days_list:
        return 0.0
    total_reduction = sum(max(0, baseline_days - d) for d in retention_days_list)
    return total_reduction / len(retention_days_list)


def compute_mgi(elements_with_specific_period: int, total_elements: int) -> float:
    """
    Minimisation Granularity Index (MGI)
    Formula: MGI = |E_element-specific| / |E_total| × 100%

    E_element-specific = RETAINED elements that received a retention period
    DIFFERENT from the 7-year (2555-day) baseline. Deleted elements are excluded
    because they have deletion triggers rather than statutory retention periods.
    Elements retained beyond the baseline (e.g., 12-yr property law) are included.

    Expected (Table 2):
        Sale: 50.9%
        Purchase: 49.7%
        Average: 50.3%
    """
    if total_elements == 0:
        return 0.0
    return (elements_with_specific_period / total_elements) * 100


def compute_rjc(elements_with_justification: int, retained_elements: int) -> float:
    """
    Retention Justification Coverage (RJC)
    Formula: RJC = |E_with-justification| / |E_retained| × 100%

    Architecturally guaranteed to be 100% because every decision generates
    a justification (Algorithm 1, line 17).

    Expected: Always 100%
    """
    if retained_elements == 0:
        return 100.0
    return (elements_with_justification / retained_elements) * 100
