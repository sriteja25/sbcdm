import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sbcdm.metrics import compute_dvrr, compute_etr, compute_mgi, compute_rjc


class TestDVRR:
    def test_purchase_scenario_expected(self):
        result = compute_dvrr(171, 100)
        assert abs(result - 41.5) < 0.5, f"Expected ~41.5%, got {result:.2f}%"

    def test_zero_deleted(self):
        result = compute_dvrr(100, 100)
        assert result == 0.0

    def test_all_deleted(self):
        result = compute_dvrr(100, 0)
        assert result == 100.0

    def test_zero_elements(self):
        result = compute_dvrr(0, 0)
        assert result == 0.0

    def test_half_deleted(self):
        result = compute_dvrr(100, 50)
        assert result == 50.0


class TestETR:
    def test_empty_list(self):
        result = compute_etr([])
        assert result == 0.0

    def test_all_baseline(self):
        # No reduction when every element has the baseline period
        result = compute_etr([2555, 2555, 2555])
        assert result == 0.0

    def test_all_zero(self):
        # Maximum reduction when every element is deleted immediately
        result = compute_etr([0, 0, 0])
        assert result == 2555.0

    def test_mixed(self):
        # One element baseline (2555), one immediate (0) → average reduction = 2555/2 = 1277.5
        result = compute_etr([2555, 0])
        assert abs(result - 1277.5) < 1.0

    def test_reasonable_range(self):
        # Paper reports ~1100-1200 days average ETR
        # Simulate some typical retention values
        days = [0] * 40 + [1825] * 30 + [2190] * 20 + [4380] * 10  # 100 elements
        result = compute_etr(days)
        assert 0 < result < 2555


class TestMGI:
    def test_zero_elements(self):
        result = compute_mgi(0, 0)
        assert result == 0.0

    def test_all_baseline(self):
        # No elements are element-specific
        result = compute_mgi(0, 100)
        assert result == 0.0

    def test_all_specific(self):
        result = compute_mgi(100, 100)
        assert result == 100.0

    def test_half_specific(self):
        result = compute_mgi(50, 100)
        assert result == 50.0

    def test_paper_range(self):
        # Paper reports ~50% MGI → roughly half the elements differ from baseline
        result = compute_mgi(85, 171)
        assert 40 < result < 60


class TestRJC:
    def test_full_coverage(self):
        result = compute_rjc(100, 100)
        assert result == 100.0

    def test_zero_retained(self):
        result = compute_rjc(0, 0)
        assert result == 100.0

    def test_partial_coverage(self):
        result = compute_rjc(80, 100)
        assert result == 80.0

    def test_always_100_when_all_justified(self):
        # RJC should be 100% when every retained element has a justification
        for n in [50, 100, 171, 254]:
            result = compute_rjc(n, n)
            assert result == 100.0
