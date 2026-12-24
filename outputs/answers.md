# Zippto Night Owl — Answers to the 12 Business Questions

| # | Business question | Answer | Query |
|---:|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | 316,981 | [Q1](query_appendix.md#q1) |
| 2 | Net GMV by city since launch (ranked) | Bengaluru: ₹32,123,771.74; Mumbai: ₹29,164,027.49; Gurugram: ₹17,017,372.66; Hyderabad: ₹16,815,852.52 | [Q2](query_appendix.md#q2) |
| 3 | Night share of delivered orders since launch | 16.89% | [Q3](query_appendix.md#q3) |
| 4 | Average GMV: night / day | ₹475.08 / ₹575.30 | [Q4](query_appendix.md#q4) |
| 5 | On-time delivery: night / day | 80.31% / 66.58% | [Q5](query_appendix.md#q5) |
| 6 | Contribution margin/order: night / day | -₹22.78 / ₹97.17 | [Q6](query_appendix.md#q6) |
| 7 | City with most negative night contribution/order | Hyderabad (-₹53.96/order) | [Q7](query_appendix.md#q7) |
| 8 | Night repeat rate | 85.72% (7,687/8,968 customers) | [Q8](query_appendix.md#q8) |
| 9 | Refund rate: night / day | 2.72% / 1.81% | [Q9](query_appendix.md#q9) |
| 10 | Duplicate order rows removed | 3,702 | [Q10](query_appendix.md#q10) |
| 11 | Raw rows with UTC-stamped timestamps | 102,224 | [Q11](query_appendix.md#q11) |
| 12 | Night orders/user: free / control; relative lift | 0.7467 / 0.6501; +14.85% (95% bootstrap CI 10.38% to 19.77%) | [Q12](query_appendix.md#q12) |

## Query text

The full SQL for each question is reproduced in [the query appendix](query_appendix.md); the source query file is `sql/answers.sql`.

## Calculation notes

- Analysis population: deduplicated, non-test, delivered orders only.
- Night is 00:00–03:59 IST; all other hours are day.
- Launch cohort begins 28 September 2026, 00:00 IST.
- Refunds are linked to the original delivered order by removing the `-R` suffix.
- Net GMV is gross GMV less linked refunded GMV.
- Contribution follows the supplied cost sheet: `22% × (GMV − discount) + delivery fee − rider cost − packaging`.
- Night fixed store cost: 16 enabled stores × 57 calendar nights × ₹2,300 = ₹2,097,600.00. Zero-order store-nights are included.
- The primary contribution calculation follows the explicit cost-sheet formula. A separate refund-adjusted sensitivity is reported in `metrics.json` because the cost sheet does not explicitly state how refunds affect the 22% gross-margin component.
- Observation cutoff is 2026-11-23T05:03:47 IST. The final timestamp is after 04:00, so the final calendar night is included in the fixed-store-cost window.
- Experiment denominator includes all assigned users, including users with zero delivered night orders.
- Bootstrap settings: 3,000 user-level resamples; random seed 20261224.

## Experiment interpretation

- Free-delivery group: 0.7467 night orders per assigned user.
- Control group: 0.6501 night orders per assigned user.
- Relative lift: 14.85% (95% bootstrap CI: 10.38% to 19.77%).
- Welch two-sample test p-value: 1.66e-10. This is evidence of a difference in order frequency, not proof of profit lift.

## Unit-economics interpretation

- Night contribution is -₹22.78 per order versus ₹97.17 during the day.
- At current average variable contribution of ₹48.71 per night order and unchanged fixed store-night costs, estimated break-even volume is about 43,063 night orders over the same observation window (+46.8% versus current volume). This is a simple static scenario, not a forecast.
- Refund-adjusted night contribution sensitivity: -₹25.62 per order.

## Business recommendation

Continue Night Owl as a controlled optimization experiment, not as a scaled rollout. Demand and order-frequency lift are real signals, but night contribution is negative after fixed store-night costs. Prioritize Hyderabad and Gurugram for store utilization and rider-cost diagnosis. Test delivery-fee and minimum-basket changes, and evaluate them on incremental contribution—not order volume alone.
