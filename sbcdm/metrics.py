"""
metrics.py
----------
The four quantitative metrics used to evaluate the SB-CDM framework
(Section 3.5 of the paper).

Each function is a pure calculation with no side effects — it takes only the
pre-computed values from process_scenario() and returns a float.

Metric summary
--------------
  DVRR  — what fraction of elements were minimised / deleted?
  ETR   — on average, how many days of exposure were removed per element?
  MGI   — what fraction of elements received a tailored retention period?
  RJC   — what fraction of retained elements carry an explicit justification?

Notes on ETR
------------
ETR contributions are floored at zero.  Some elements (e.g. 12-year property
deeds) have a statutory retention period longer than the 7-year baseline used
for comparison.  Including negative contributions would penalise the framework
for correctly applying a longer statutory obligation, which is not the intent
of the metric.

Notes on MGI
------------
Only retained elements count towards element_specific_period.  Deleted
elements receive deletion triggers rather than ongoing retention periods, so
comparing their implicit "retention" against the 7-year baseline is not
meaningful.  An element retained at exactly 2555 days (the baseline) is also
excluded because it received no tailored treatment.
"""

from typing import List


def compute_dvrr(total_elements: int, retained_elements: int) -> float:
    """
    Data Volume Reduction Ratio (DVRR).

    Formula:  DVRR = (|E_baseline| - |E_SB-CDM|) / |E_baseline| * 100

    Where:
      |E_baseline|  = total elements (all retained under uniform 7-yr policy)
      |E_SB-CDM|    = elements still in the system after SB-CDM processing

    An element counts as retained if its technique is one of:
    RETAIN, ENCRYPTED_ARCHIVE, PSEUDONYMIZE, HASH_RETAIN.

    Expected (Table 2, purchase scenario): (171 - 100) / 171 = 41.5%
    """
    if total_elements == 0:
        return 0.0
    return ((total_elements - retained_elements) / total_elements) * 100


def compute_etr(retention_days_list: List[int], baseline_days: int = 2555) -> float:
    """
    Exposure Time Reduction (ETR).

    Formula:  ETR = (1 / |E|) * sum( max(0, T_baseline - T_SB-CDM_i) )

    T_baseline    = 2555 days (7-year uniform retention)
    T_SB-CDM_i    = the SB-CDM retention period for element i

    The max(0, ...) floor prevents elements with statutory periods longer
    than the baseline (e.g. 12-year property deeds) from producing negative
    contributions and distorting the average.

    Expected (Table 2): Sale ≈ 1167d, Purchase ≈ 1110d, Average ≈ 1139d
    """
    if not retention_days_list:
        return 0.0
    total_reduction = sum(max(0, baseline_days - d) for d in retention_days_list)
    return total_reduction / len(retention_days_list)


def compute_mgi(elements_with_specific_period: int, total_elements: int) -> float:
    """
    Minimisation Granularity Index (MGI).

    Formula:  MGI = |E_element-specific| / |E_total| * 100

    E_element-specific = retained elements whose SB-CDM retention period
                         differs from the 7-year (2555-day) baseline.
                         Includes elements retained for longer than baseline
                         (e.g. property deeds at 12 years).

    Deleted elements are excluded from the numerator because they have
    deletion triggers rather than ongoing statutory retention periods.

    Expected (Table 2): Sale ≈ 50.9%, Purchase ≈ 49.7%, Average ≈ 50.3%
    """
    if total_elements == 0:
        return 0.0
    return (elements_with_specific_period / total_elements) * 100


def compute_rjc(elements_with_justification: int, retained_elements: int) -> float:
    """
    Retention Justification Coverage (RJC).

    Formula:  RJC = |E_with-justification| / |E_retained| * 100

    Every retained element must carry an explicit regulatory justification.
    Because the rule engine always populates the justification field before
    building the decision object, this metric is architecturally guaranteed
    to be 100% — it exists as a verification check rather than a variable
    outcome.

    Expected (Table 2): 100% for both scenarios.
    """
    if retained_elements == 0:
        return 100.0
    return (elements_with_justification / retained_elements) * 100
