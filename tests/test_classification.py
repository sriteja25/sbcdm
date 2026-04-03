import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sbcdm.models import DataElement, Classification
from sbcdm.classification_engine import classify_element, get_excel_classification


def make_element(name: str, classification: str = "Legal-Obligation") -> DataElement:
    return DataElement(
        id="test_001",
        name=name,
        purpose="test purpose",
        step=1,
        stage="initial_quote",
        classification_from_excel=classification,
        action_from_excel="Retain",
        trigger_from_excel="Never",
        retention_from_excel="6 years",
        justification_from_excel="SRA Code paragraph 8.3",
    )


class TestClassificationNormalisation:
    def test_trasnaction_typo_maps_to_purpose_served(self):
        elem = make_element("Session data", "Purpose-Served")
        result = get_excel_classification(elem)
        assert result == Classification.PURPOSE_SERVED

    def test_transaction_maps_to_purpose_served(self):
        elem = make_element("Form tracking data", "Purpose-Served")
        result = get_excel_classification(elem)
        assert result == Classification.PURPOSE_SERVED

    def test_legal_obligation_preserved(self):
        elem = make_element("Executed contract", "Legal-Obligation")
        result = get_excel_classification(elem)
        assert result == Classification.LEGAL_OBLIGATION

    def test_verification_preserved(self):
        elem = make_element("Source of Funds Evidence Documents", "Verification")
        result = get_excel_classification(elem)
        assert result == Classification.VERIFICATION


class TestKeywordClassifier:
    def test_session_data_is_purpose_served(self):
        elem = make_element("Session data")
        result = classify_element(elem)
        assert result == Classification.PURPOSE_SERVED

    def test_source_of_funds_is_verification(self):
        elem = make_element("Source of Funds Evidence Documents")
        result = classify_element(elem)
        assert result == Classification.VERIFICATION

    def test_contract_is_legal_obligation(self):
        elem = make_element("Executed contract")
        result = classify_element(elem)
        assert result == Classification.LEGAL_OBLIGATION

    def test_audit_log_is_legal_obligation(self):
        elem = make_element("Audit Log")
        result = classify_element(elem)
        assert result == Classification.LEGAL_OBLIGATION

    def test_mortgage_details_is_legal_obligation(self):
        elem = make_element("Mortgage Details")
        result = classify_element(elem)
        assert result == Classification.LEGAL_OBLIGATION

    def test_unknown_element_defaults_to_legal_obligation(self):
        elem = make_element("Some unknown data element XYZ")
        result = classify_element(elem)
        assert result == Classification.LEGAL_OBLIGATION

    def test_otp_data_is_purpose_served(self):
        elem = make_element("OTP data")
        result = classify_element(elem)
        assert result == Classification.PURPOSE_SERVED

    def test_kyc_is_verification(self):
        elem = make_element("KYC verification record")
        result = classify_element(elem)
        assert result == Classification.VERIFICATION


class TestExcelLoadClassification:
    def test_load_sale_scenario(self):
        from sbcdm.data_loader import load_scenario
        elements = load_scenario("data/salescenariotemplate.xlsx", "sale")
        assert len(elements) > 0
        # All elements should have a valid classification
        valid_classifications = {"Purpose-Served", "Legal-Obligation", "Verification"}
        for elem in elements:
            assert elem.classification_from_excel in valid_classifications, (
                f"Invalid classification for {elem.name}: {elem.classification_from_excel}"
            )

    def test_load_purchase_scenario(self):
        from sbcdm.data_loader import load_scenario
        elements = load_scenario("data/purchasescenariotemplate.xlsx", "purchase")
        assert len(elements) == 171, f"Expected 171 purchase elements, got {len(elements)}"
