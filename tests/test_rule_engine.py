import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sbcdm.data_loader import load_scenario
from sbcdm.rule_engine import process_element, process_scenario
from sbcdm.models import DataElement, Classification, Technique
from sbcdm.technique_selector import DELETED_TECHNIQUES


def make_element(
    name: str,
    classification: str = "Legal-Obligation",
    action: str = "Retain",
    trigger: str = "Never",
    retention: str = "6 years",
    justification: str = "SRA Code paragraph 8.3",
) -> DataElement:
    return DataElement(
        id="test_001",
        name=name,
        purpose="test purpose",
        step=1,
        stage="initial_quote",
        classification_from_excel=classification,
        action_from_excel=action,
        trigger_from_excel=trigger,
        retention_from_excel=retention,
        justification_from_excel=justification,
    )


class TestProcessElement:
    def test_returns_decision_and_audit(self):
        elem = make_element("Executed contract")
        decision, audit = process_element(elem)
        assert decision is not None
        assert audit is not None

    def test_decision_has_non_empty_justification(self):
        elem = make_element("Executed contract")
        decision, audit = process_element(elem)
        assert decision.justification.strip() != ""

    def test_audit_has_non_empty_justification(self):
        elem = make_element("Executed contract")
        decision, audit = process_element(elem)
        assert audit.justification.strip() != ""

    def test_legal_obligation_not_deleted(self):
        elem = make_element("Executed contract", classification="Legal-Obligation", action="Retain")
        decision, _ = process_element(elem)
        assert decision.classification == Classification.LEGAL_OBLIGATION
        assert decision.technique not in DELETED_TECHNIQUES

    def test_purpose_served_can_be_deleted(self):
        elem = make_element(
            "Session data",
            classification="Purpose-Served",
            action="Delete",
            trigger="Active session end",
            retention="Immediate deletion after session expires",
            justification="Session data serves temporary authentication purpose only",
        )
        decision, _ = process_element(elem)
        assert decision.classification == Classification.PURPOSE_SERVED
        assert decision.technique == Technique.DELETE

    def test_verification_produces_valid_decision(self):
        elem = make_element(
            "Source of Funds Evidence Documents",
            classification="Verification",
            action="Encrypted Archive",
            trigger="Risk assessment",
            retention="Risk assessment + 5 years",
            justification="AML regulations require 5-year retention",
        )
        decision, _ = process_element(elem)
        assert decision.classification == Classification.VERIFICATION
        assert decision.is_retained


class TestProcessScenario:
    @pytest.fixture(scope="class")
    def purchase_elements(self):
        return load_scenario("data/purchasescenariotemplate.xlsx", "purchase")

    @pytest.fixture(scope="class")
    def sale_elements(self):
        return load_scenario("data/salescenariotemplate.xlsx", "sale")

    def test_purchase_total_elements(self, purchase_elements):
        assert len(purchase_elements) == 171

    def test_purchase_scenario_retained_count(self, purchase_elements):
        results = process_scenario(purchase_elements)
        assert results["summary"]["retained"] == 100, (
            f"Expected 100 retained, got {results['summary']['retained']}"
        )

    def test_every_element_has_decision(self, purchase_elements):
        results = process_scenario(purchase_elements)
        assert len(results["decisions"]) == 171

    def test_every_element_has_audit_record(self, purchase_elements):
        results = process_scenario(purchase_elements)
        assert len(results["audit_trail"]) == 171

    def test_no_empty_justifications(self, purchase_elements):
        results = process_scenario(purchase_elements)
        for decision in results["decisions"]:
            assert decision.justification.strip() != "", (
                f"Empty justification for {decision.element_name}"
            )

    def test_rjc_is_100_percent(self, purchase_elements):
        from sbcdm.metrics import compute_rjc
        results = process_scenario(purchase_elements)
        rjc = compute_rjc(results["justified_count"], results["summary"]["retained"])
        assert rjc == 100.0

    def test_dvrr_matches_paper(self, purchase_elements):
        from sbcdm.metrics import compute_dvrr
        results = process_scenario(purchase_elements)
        total = results["summary"]["total_elements"]
        retained = results["summary"]["retained"]
        dvrr = compute_dvrr(total, retained)
        assert abs(dvrr - 41.5) < 1.0, f"DVRR={dvrr:.2f}%, expected ~41.5%"

    def test_all_legal_obligation_preserved(self, purchase_elements):
        """
        Legal-Obligation elements must not be fully deleted.
        PARTIAL_DELETE is allowed (summary is retained); only complete DELETE
        and REDUCTION are forbidden for Legal-Obligation classification.
        """
        results = process_scenario(purchase_elements)
        fully_deleted = {Technique.DELETE, Technique.REDUCTION}
        for decision in results["decisions"]:
            if decision.classification == Classification.LEGAL_OBLIGATION:
                assert decision.technique not in fully_deleted, (
                    f"Legal-Obligation element fully deleted: {decision.element_name}"
                )

    def test_purpose_served_higher_deletion_rate(self, purchase_elements):
        results = process_scenario(purchase_elements)
        ps_total = results["summary"]["by_classification"].get("Purpose-Served", {}).get("total", 0)
        ps_deleted = results["summary"]["by_classification"].get("Purpose-Served", {}).get("deleted", 0)
        if ps_total > 0:
            deletion_rate = ps_deleted / ps_total * 100
            assert deletion_rate > 50, (
                f"Expected >50% Purpose-Served deleted, got {deletion_rate:.1f}%"
            )
