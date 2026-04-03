# SB-CDM: Stage-Based Contextual Data Minimisation Framework

Reference implementation of the SB-CDM framework presented in:

> **Progressive Data Minimisation for Multi-Regulatory Compliance in Legal Information Systems**
> Chilakamarri, S., Mouratidis, H., Al-Naday, M.F.H., Barakat, L., & Harrington-Rutterford, L.
> RCIS 2026

---

## Overview

Residential conveyancing transactions generate data elements across up to ten
workflow stages, each carrying obligations under different regulatory frameworks.
A uniform "keep everything for seven years" policy over-retains data that has no
ongoing legal basis, exposing clients to unnecessary privacy risk.

SB-CDM addresses this by classifying each element according to its continuing
legal necessity at every stage, resolving which regulatory framework governs
its retention period, selecting an appropriate minimisation technique, and
recording every decision in an immutable audit trail.

The framework supports five regulatory frameworks simultaneously:

| Framework | Retention | Reference |
|-----------|-----------|-----------|
| GDPR | 1 year (default) | Article 5(1)(e) |
| Money Laundering Regulations 2017 | 5 years | Regulation 40 |
| SRA Code of Conduct | 6 years | Paragraph 8.3 |
| HMRC Self-Assessment | 6 years | — |
| Limitation Act 1980 (property) | 12 years | Section 8(1) |

When multiple frameworks apply to a single element, the most restrictive
(longest) requirement governs — the monotonicity property from Algorithm 2.

---

## Repository Layout

```
sbcdm/
├── sbcdm/
│   ├── config.py                 # Stage order, retention constants, thresholds
│   ├── models.py                 # DataElement, MinimisationDecision, AuditRecord
│   ├── data_loader.py            # Excel → DataElement; handles section headers
│   ├── classification_engine.py  # Algorithm 1 — keyword classification
│   ├── trigger_engine.py         # Algorithm 1 — trigger parsing
│   ├── precedence_resolver.py    # Algorithm 2 — multi-framework precedence
│   ├── technique_selector.py     # Technique normalisation and retained/deleted logic
│   ├── rule_engine.py            # Algorithm 1 — full pipeline + audit generation
│   └── metrics.py                # DVRR, ETR, MGI, RJC
├── data/
│   ├── salescenariotemplate.xlsx      # 254 elements, 10 steps
│   └── purchasescenariotemplate.xlsx  # 171 elements, 8 active steps
├── output/                       # Audit trail JSON files (generated at runtime)
├── run.py                        # Evaluation runner
├── requirements.txt
└── tests/
    ├── test_classification.py
    ├── test_precedence.py
    ├── test_rule_engine.py
    └── test_metrics.py
```

---

## Getting Started

**Install dependencies:**
```bash
pip install -r requirements.txt
```

**Run the full evaluation:**
```bash
python run.py
```

This processes both scenario files, prints per-scenario results and a combined
summary table, and writes audit trails to `output/`.

**Single scenario:**
```bash
python run.py --file data/purchasescenariotemplate.xlsx
```

**Simulate an abandoned transaction:**
```bash
python run.py --abandon-at pre_exchange      # exchange failure — survey findings
python run.py --abandon-at risk_assessment   # AML/KYC flag raised
```

Complete and abandoned transactions use the same rule engine pipeline.  The
`--abandon-at` flag simply limits which elements are loaded; the runner then
auto-detects the highest stage present and labels the run accordingly.

**Run tests:**
```bash
pytest tests/ -v
```

---

## Algorithms

**Algorithm 1 — Rule Engine Decision Flow** ([sbcdm/rule_engine.py](sbcdm/rule_engine.py))

For each data element:
1. Classify as Purpose-Served, Legal-Obligation, or Verification
2. Evaluate the trigger event that initiates minimisation
3. Resolve multi-regulatory precedence to determine the governing retention period
4. Select the appropriate minimisation technique
5. Produce an immutable audit record

**Algorithm 2 — Multi-Regulatory Precedence Resolution** ([sbcdm/precedence_resolver.py](sbcdm/precedence_resolver.py))

Identifies all applicable regulatory frameworks for an element, then selects the
one with the longest retention period as the governing framework (most-restrictive-
requirement rule).  Elements with retention ≥ 6 years, or containing high-sensitivity
personal data, are directed to encrypted archival.

---

## Metrics

Four metrics quantify the framework's performance against a baseline of uniform
seven-year retention (Section 3.5).

| Metric | Formula | Purchase result |
|--------|---------|-----------------|
| DVRR — Data Volume Reduction Ratio | `(total − retained) / total × 100` | 41.5% |
| ETR — Exposure Time Reduction | `mean( max(0, 2555 − T_i) )` | ~1198 days |
| MGI — Minimisation Granularity Index | `retained_with_tailored_period / total × 100` | ~53% |
| RJC — Retention Justification Coverage | `justified / retained × 100` | 100% |

RJC is architecturally guaranteed to be 100% because the rule engine always
populates the justification field before writing the audit record.

---

## Audit Trail Format

Every element produces a JSON record written to `output/`:

```json
{
  "element": "Executed contracts (both parts)",
  "classification": "Legal-Obligation",
  "frameworks": ["property-12yr", "SRA-6yr"],
  "precedence": "property",
  "retention": "12yr",
  "justification": "Limitation Act 1980 s.8(1)",
  "technique": "Encrypted_Archive",
  "date": "2026-04-03"
}
```

---

## Data

The `data/` directory contains the scenario workbooks used in the evaluation.
Each workbook has ten "Step N" sheets covering the full conveyancing workflow,
plus a "Scenario Info" sheet with transaction metadata.

Rows where the Classification column is empty are section headers inserted for
readability in the spreadsheet; the data loader skips them automatically.

---

## License

MIT
