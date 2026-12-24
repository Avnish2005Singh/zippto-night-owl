# Zippto Night Owl — Late-Night Delivery Unit Economics

**End-to-end data analytics case study** · Python · pandas · SQL · Jupyter · Experiment analysis · GitHub Actions

> **Executive takeaway:** Night Owl generates measurable demand, but its current late-night operating model is contribution-negative after fixed store-night costs. Free delivery increases night order frequency per assigned user by 14.85%, but the usage lift is not evidence of profit lift. Continue as a controlled optimization experiment; do not scale the current model unchanged.

## Business context

Zippto launched midnight–4 AM delivery in four cities on 28 September 2026. Half of assigned users received free delivery as part of a randomized experiment. This project answers the 12 questions in the supplied India AI Open case study using the provided v1.1 dataset.

## Headline results

| KPI | Result |
|---|---:|
| Raw order rows | 340,249 |
| Duplicate rows removed | 3,702 |
| Clean delivered orders, all 16 weeks | **316,981** |
| Delivered orders since launch | 173,726 |
| Night orders since launch | 29,343 |
| Night share | 16.89% |
| Night AOV / Day AOV | ₹475.08 / ₹575.30 |
| Night on-time / Day on-time | 80.31% / 66.58% |
| Night contribution / Day contribution per order | **-₹22.78 / +₹97.17** |
| Night repeat rate | 85.72% (7,687 of 8,968 night customers) |
| Night refund rate / Day refund rate | 2.72% / 1.81% |
| Free-delivery experiment lift | **+14.85%** |
| 95% bootstrap interval for experiment lift | +10.38% to +19.77% |
| City with worst night contribution/order | Hyderabad (-₹53.96) |

City net GMV since launch ranks Bengaluru first (₹32.12M), followed by Mumbai (₹29.16M), Gurugram (₹17.02M) and Hyderabad (₹16.82M).

## Business interpretation

- Night orders are a meaningful 16.89% of launch-period delivered orders.
- Night delivery is more often on time than day delivery, but night AOV is lower.
- Night contribution is negative after allocating fixed costs to every night-enabled store-night, including zero-order nights.
- Hyderabad and Gurugram are the two weakest cities on night contribution per order.
- Free delivery increases night orders per assigned user, but the experiment does not measure profit impact.
- At current variable contribution and fixed store costs, break-even is approximately 43,063 night orders over the same observation window, 46.8% above current volume. This is a static scenario, not a forecast.

## Visual findings

### Net GMV by city

![Net GMV by city](outputs/city_net_gmv.png)

### Night contribution margin by city

![Night contribution by city](outputs/night_contribution_by_city.png)

### Free-delivery experiment

![Experiment lift](outputs/experiment_lift.png)

## Repository structure

```text
zippto-night-owl/
├── data/                           # Original exercise data and questions
├── src/
│   ├── analyze.py                  # CLI entry point
│   └── zippto_night_owl/
│       ├── pipeline.py             # Cleaning, metrics, tests and chart pipeline
│       ├── artifacts.py            # HTML, Excel and PDF report generation
│       ├── cli.py                  # Command-line interface
│       └── __init__.py
├── sql/
│   ├── answers.sql                 # PostgreSQL query equivalents for all 12 questions
│   └── README.md                   # Staging-table assumptions
├── notebooks/
│   └── Zippto_Night_Owl_Analysis.ipynb
├── outputs/
│   ├── answers.md                  # 12 answers with query references
│   ├── business_takeaways.md       # Concise business findings
│   ├── answers_table.csv           # Machine-readable 12-answer table
│   ├── query_appendix.md           # Full SQL query text for all 12 answers
│   ├── metrics.json                # Exact machine-readable metrics
│   ├── data_quality.json           # Cleaning and reconciliation audit
│   ├── run_manifest.json           # Reproducibility parameters
│   ├── city_net_gmv.csv
│   ├── city_night_contribution.csv
│   ├── experiment_summary.csv
│   ├── unit_economics.csv
│   └── *.png                       # Reproducible charts
├── reports/
│   ├── executive_report.html       # Self-contained visual report
│   ├── Zippto_Executive_Report.pdf # Shareable executive report
│   └── Zippto_Analysis_Workbook.xlsx
├── docs/
│   ├── assumptions_and_definitions.md
│   ├── data_dictionary.md
│   └── decision_memo.md
├── tests/
│   └── test_pipeline.py
├── .github/workflows/ci.yml
├── pyproject.toml
├── requirements.txt
└── Makefile
```

## Run locally

Python 3.10 or newer is recommended.

```bash
# 1. Create and activate an environment
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# 2. Install dependencies
python -m pip install -r requirements.txt

# 3. Rebuild all analysis outputs and reports
python src/analyze.py

# 4. Run automated tests
python -m unittest discover -s tests -v
```

Optional CLI arguments:

```bash
python src/analyze.py --data-dir data --output-dir outputs --bootstrap-reps 3000 --seed 20261224
```

The pipeline regenerates:
- `outputs/answers.md`, `metrics.json`, `data_quality.json` and CSV result tables;
- three PNG charts;
- a self-contained HTML report, Excel workbook and PDF executive report under `reports/`.

## Analysis methodology

1. Parse explicit `Z` timestamps as UTC and convert to `Asia/Kolkata`; treat naive timestamps as IST.
2. Standardize city values, including `BLR` → Bengaluru and `Hyd` → Hyderabad.
3. Normalize timestamps before deduplication. Validate that duplicate order IDs agree on all business fields; stop if a conflict exists. This dataset has 3,702 equivalent duplicate rows.
4. Exclude test orders and non-delivered orders from the delivered-order analysis population.
5. Deduplicate refund rows and link each refund to its original order using the `-R` suffix. Attribute refunds to the original order's city, daypart and launch cohort.
6. Calculate net GMV as GMV less linked refunds.
7. Calculate contribution using the explicit cost-sheet definition: `22% × (GMV − discount) + delivery fee − rider cost − packaging`. Subtract fixed night store costs from night contribution.
8. Include every night-enabled store-night in the fixed-cost denominator, including store-nights with zero orders. The observation cutoff is 23 November 2026 at 05:03:47 IST, so the 23 November night window is included.
9. Calculate experiment order frequency per assigned user, including assigned users with zero night orders. Estimate uncertainty using a user-level bootstrap and report a Welch test as supplementary evidence.

## Important assumptions and caveats

- The cost sheet does not explicitly specify whether refunded GMV should reduce the 22% gross-margin component in contribution. The primary result follows the explicit formula; a refund-adjusted sensitivity is also reported.
- The experiment measures night orders per assigned user, not contribution, profit or lifetime value.
- Break-even volume assumes unchanged variable contribution per order and unchanged fixed store-night cost. It is a static scenario.
- See [`docs/assumptions_and_definitions.md`](docs/assumptions_and_definitions.md) for the complete decision log.

## Quality assurance

The test suite covers timestamp conversion, city alias normalization, duplicate consistency, row accounting, refund linkage, night/day partitioning, zero-order store-night allocation, city-level contribution reconciliation, experiment lift and required outputs.

GitHub Actions reruns the analysis and tests on every push and pull request.

## Deliverables

See [SUBMISSION_GUIDE.md](SUBMISSION_GUIDE.md) for the recommended files to submit.

- [12-question answer table](outputs/answers.md)
- [Full SQL query appendix](outputs/query_appendix.md)
- [Business takeaways](outputs/business_takeaways.md)
- [Executive decision memo](docs/decision_memo.md)
- [HTML executive report](reports/executive_report.html)
- [PDF executive report](reports/Zippto_Executive_Report.pdf)
- [Excel analysis workbook](reports/Zippto_Analysis_Workbook.xlsx)

## Data provenance

All findings are derived from the supplied Zippto Night Owl v1.1 dataset and its `questions.md` definitions. No external data is added.
