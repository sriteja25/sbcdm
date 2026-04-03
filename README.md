# SB-CDM: Stage-Based Contextual Data Minimisation Framework

Implementation of the SB-CDM framework from:

> **Progressive Data Minimisation for Multi-Regulatory Compliance in Legal Information Systems**  
> Chilakamarri, S., Mouratidis, H., Al-Naday, M.F.H., Barakat, L., & Harrington-Rutterford, L.  
> RCIS 2026

## Quick Start

```bash
pip install -r requirements.txt
python run.py
```

## What This Does

Processes residential conveyancing transaction data through the SB-CDM
rule engine, demonstrating progressive data minimisation across multi-stage
legal workflows while maintaining compliance with five regulatory frameworks
(GDPR, MLR 2017, SRA, Property Law, HMRC).

Each data element in the conveyancing transaction is classified, evaluated
against applicable regulatory retention requirements, assigned a minimisation
technique, and given a retention period governed by the most restrictive
applicable framework. Every decision produces an immutable JSON audit record.

## Repository Contents

```
sbcdm/
├── sbcdm/                        # Core framework modules
│   ├── config.py                 # Stage definitions, retention constants
│   ├── models.py                 # DataElement, MinimisationDecision, AuditRecord
│   ├── data_loader.py            # Excel → DataElement loading
│   ├── classification_engine.py  # Algorithm 1 — Classification
│   ├── trigger_engine.py         # Algorithm 1 — Trigger evaluation
│   ├── precedence_resolver.py    # Algorithm 2 — Multi-regulatory precedence
│   ├── technique_selector.py     # Minimisation technique normalisation
│   ├── rule_engine.py            # Algorithm 1 — Full pipeline + audit
│   └── metrics.py                # DVRR, ETR, MGI, RJC
├── data/
│   ├── salescenariotemplate.xlsx      # 254 elements across 10 steps
│   └── purchasescenariotemplate.xlsx  # 171 elements across 8 active steps
├── output/                       # Generated audit trails (JSON)
├── run.py                        # Unified runner — auto-detects complete vs abandoned
└── tests/                        # 74 unit and integration tests
```

## Algorithms

- **Algorithm 1** (Rule Engine Decision Flow): [sbcdm/rule_engine.py](sbcdm/rule_engine.py)
- **Algorithm 2** (Multi-Regulatory Precedence Resolution): [sbcdm/precedence_resolver.py](sbcdm/precedence_resolver.py)
- **Classification Engine**: [sbcdm/classification_engine.py](sbcdm/classification_engine.py)
- **Metrics (DVRR, ETR, MGI, RJC)**: [sbcdm/metrics.py](sbcdm/metrics.py)

## Usage

```bash
# Full evaluation — both scenarios, auto-detected as complete transactions
python run.py

# Single file
python run.py --file data/purchasescenariotemplate.xlsx

# Simulate abandoned transaction (edge case) — same pipeline, capped at a stage
python run.py --abandon-at pre_exchange       # survey/enquiry failure
python run.py --abandon-at risk_assessment    # AML/KYC flag
```

The runner detects completion status automatically: if the highest stage present
in the loaded elements is `completion` or `post_completion`, it's a complete
transaction; otherwise it reports as abandoned at the last stage reached.

## Running Tests

```bash
pytest tests/ -v
```

All 74 tests pass, including:
- Excel loading and classification normalisation
- Retention period parsing for 20+ string formats
- Framework precedence resolution (monotonicity property)
- Full purchase scenario: 171 elements, 100 retained, DVRR=41.5%
- RJC=100% (architecturally guaranteed by audit generation)

## Quantitative Results (Table 2 Reproduction)

| Scenario | Elements | Retained | DVRR   | ETR      | MGI   | RJC    |
|----------|----------|----------|--------|----------|-------|--------|
| Sale     | 254      | 161 (63%)| 36.6%  | ~1115d   | 48.8% | 100.0% |
| Purchase | 171      | 100 (58%)| 41.5%  | ~1198d   | 53.2% | 100.0% |
| Average  | 212      | 130      | 39.1%  | ~1156d   | 51.0% | 100.0% |

**Paper targets (Table 2):** Purchase DVRR=41.5% ✓, Purchase retained=100/171 ✓, RJC=100% ✓

## Metrics Definitions

- **DVRR** (Data Volume Reduction Ratio): Fraction of elements no longer retained under SB-CDM vs uniform 7-year baseline
- **ETR** (Exposure Time Reduction): Average reduction in retention duration per element vs baseline (floored at 0)
- **MGI** (Minimisation Granularity Index): Fraction of all elements where retained elements receive tailored (non-7yr) retention periods
- **RJC** (Retention Justification Coverage): Fraction of retained elements with explicit regulatory justification (always 100%)

## Regulatory Frameworks

| Framework | Period | Reference |
|-----------|--------|-----------|
| GDPR      | 1 year (default) | Art 5(1)(e) |
| MLR 2017  | 5 years | Regulation 40 |
| SRA Code  | 6 years | Paragraph 8.3 |
| HMRC      | 6 years | Self-Assessment |
| Property Law | 12 years | Limitation Act 1980 s.8(1) |

The most restrictive applicable framework governs each element's retention period (Algorithm 2 monotonicity property).

## Audit Trail Format

Each processed element produces a JSON audit record:

```json
{
  "element": "executed_10901290_2024_001",
  "classification": "Legal-Obligation",
  "frameworks": ["property-12yr", "SRA-6yr", "GDPR-Art5(1)(c)"],
  "precedence": "property",
  "retention": "12yr",
  "justification": "Limitation Act 1980 s.8(1)",
  "technique": "Encrypted_Archive",
  "date": "2026-04-03"
}
```

Audit trails are saved to `output/sale_audit_trail.json` and `output/purchase_audit_trail.json`.

## Edge Cases (Section 4.5)

The same pipeline handles complete and abandoned transactions — the runner
auto-detects which based on the stages present in the loaded data:

```bash
# Exchange failure — abandoned during pre-exchange (survey findings)
python run.py --abandon-at pre_exchange

# Risk assessment failure — AML flag raised
python run.py --abandon-at risk_assessment
```

Purpose-Served data is minimised regardless of outcome; Legal-Obligation and
Verification data is preserved per regulatory requirements.

## License

[Your license]
