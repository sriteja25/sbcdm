import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sbcdm.models import DataElement, Technique
from sbcdm.precedence_resolver import resolve_precedence, parse_retention_days, identify_frameworks


def make_element(name: str, justification: str = "", retention: str = "6 years") -> DataElement:
    return DataElement(
        id="test_001",
        name=name,
        purpose="test purpose",
        step=1,
        stage="initial_quote",
        classification_from_excel="Legal-Obligation",
        action_from_excel="Retain",
        trigger_from_excel="Never",
        retention_from_excel=retention,
        justification_from_excel=justification,
    )


class TestRetentionDaysParsing:
    def test_immediate(self):
        assert parse_retention_days("Immediate deletion") == 0

    def test_14_days(self):
        assert parse_retention_days("File setup + 14 days cooling off period") == 14

    def test_30_days(self):
        assert parse_retention_days("Exchange + 30 days") == 30

    def test_90_days(self):
        assert parse_retention_days("Risk assessment + 90 days") == 90

    def test_1_year(self):
        assert parse_retention_days("Exchange + 1 year") == 365

    def test_2_years(self):
        assert parse_retention_days("Completion + 2 years") == 730

    def test_5_years(self):
        assert parse_retention_days("5 years") == 1825

    def test_5_years_variant(self):
        assert parse_retention_days("5 Years minimum after the last completed case") == 1825

    def test_6_years(self):
        assert parse_retention_days("6 years from completion") == 2190

    def test_7_years(self):
        assert parse_retention_days("Minimum 7 Years") == 2555

    def test_7_years_from_completion(self):
        assert parse_retention_days("7 years from completion") == 2555

    def test_12_years(self):
        assert parse_retention_days("12 years from completion") == 4380

    def test_duration_ownership_12_years(self):
        assert parse_retention_days("Duration of ownership + 12 years") == 4380

    def test_after_otp_used(self):
        assert parse_retention_days("After OTP used") == 0


class TestFrameworkIdentification:
    def test_sra_justification(self):
        fws = identify_frameworks("SRCA guidelines + contract enforceability", "executed contract")
        names = [f["name"] for f in fws]
        assert any("SRA" in n or "PROPERTY" in n for n in names)

    def test_aml_justification(self):
        fws = identify_frameworks("AML regulations require 5-year retention", "Source of Funds")
        names = [f["name"] for f in fws]
        assert "MLR_2017" in names

    def test_hmrc_justification(self):
        fws = identify_frameworks("HMRC Self-Assessment requirements", "SDLT return")
        names = [f["name"] for f in fws]
        assert "HMRC" in names

    def test_property_law_justification(self):
        fws = identify_frameworks("Limitation Act 1980 s.8(1)", "executed deed")
        names = [f["name"] for f in fws]
        assert "PROPERTY_LAW" in names

    def test_gdpr_justification(self):
        fws = identify_frameworks("GDPR Article 5(2) accountability", "audit log")
        names = [f["name"] for f in fws]
        assert "GDPR" in names


class TestPrecedenceResolution:
    def test_executed_contract_12yr(self):
        elem = make_element(
            "Executed contract",
            justification="Limitation Act 1980 s.8(1)",
            retention="12 years from completion",
        )
        result = resolve_precedence(elem)
        assert result["retention_period_days"] == 4380
        assert result["governing_framework"] == "PROPERTY_LAW"

    def test_aml_verification_5yr(self):
        elem = make_element(
            "Source of Funds Evidence Documents",
            justification="AML regulations 5-year retention",
            retention="5 years",
        )
        result = resolve_precedence(elem)
        assert result["retention_period_days"] == 1825
        assert result["governing_framework"] == "MLR_2017"

    def test_sdlt_return_6yr(self):
        elem = make_element(
            "SDLT return",
            justification="HMRC Self-Assessment",
            retention="6 years from filing",
        )
        result = resolve_precedence(elem)
        assert result["retention_period_days"] == 2190
        assert result["governing_framework"] == "HMRC"

    def test_no_framework_gdpr_default(self):
        elem = make_element(
            "Some operational data",
            justification="",
            retention="",
        )
        result = resolve_precedence(elem)
        # Should default to GDPR (365 days minimum)
        assert result["governing_framework"] == "GDPR"
        assert result["retention_period_days"] >= 365

    def test_encrypted_archive_for_6yr_plus(self):
        elem = make_element(
            "Client file",
            justification="SRA Code paragraph 8.3",
            retention="6 years from completion",
        )
        result = resolve_precedence(elem)
        assert result["retention_period_days"] >= 2190
        assert result["technique"] == Technique.ENCRYPTED_ARCHIVE

    def test_retain_for_short_period(self):
        elem = make_element(
            "Mortgage Details",
            justification="Completion accounting",
            retention="1 year",
        )
        result = resolve_precedence(elem)
        assert result["technique"] == Technique.RETAIN

    def test_monotonicity(self):
        """Adding more frameworks never decreases retention period."""
        elem_single = make_element(
            "SDLT return",
            justification="HMRC Self-Assessment",
            retention="6 years",
        )
        elem_multi = make_element(
            "SDLT return Limitation Act property",
            justification="HMRC Self-Assessment Limitation Act 1980 s.8(1)",
            retention="12 years from completion",
        )
        single_result = resolve_precedence(elem_single)
        multi_result = resolve_precedence(elem_multi)
        assert multi_result["retention_period_days"] >= single_result["retention_period_days"]
