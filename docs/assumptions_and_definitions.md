# Assumptions and definitions

This document records the decisions used in the analysis so reviewers can distinguish source instructions from implementation choices.

## Source-defined rules

- **Night:** orders placed from 00:00 to 04:00 IST; implemented as local hour 0, 1, 2 or 3.
- **Launch cohort:** orders placed on or after 28 September 2026, 00:00 IST.
- **Analysis base:** cleaned delivered orders only; remove duplicates and test orders; standardize city spellings; convert timestamps to IST.
- **Refunds:** separate negative-GMV rows linked to their original order IDs.
- **Contribution formula:** the supplied cost sheet defines net revenue as 22% of (GMV − discount) plus delivery fee. Subtract rider cost, packaging and night store costs.
- **Night store cost:** apply the fixed store-night cost to every night-enabled store-night, including store-nights with zero orders.

## Implementation choices

1. **Duplicate handling:** timestamps are normalized to IST before deduplication. Duplicate rows are checked across customer, store, rider, city, local timestamp, status, GMV, discount, fee, promise/delivery minutes and test flag. If any duplicate order ID conflicts on these fields, the pipeline stops rather than silently choosing one row. In this dataset, all 3,702 duplicate rows are equivalent after timestamp normalization.
2. **City aliases:** `Bangalore`, `Bengaluru`, `BLR` → Bengaluru; `Bombay`, `Mumbai` → Mumbai; `Gurgaon`, `Gurugram` → Gurugram; `Hyd`, `Hyderabad` → Hyderabad.
3. **UTC timestamps:** values with an explicit `Z` suffix are UTC and converted to `Asia/Kolkata`. Naive timestamps are treated as IST, consistent with the source-system mix.
4. **Refund attribution:** refund rows are deduplicated by their refund order ID, then linked to the original delivered order using the documented `-R` suffix. Refunds are attributed to the original order's city, launch cohort and daypart.
5. **Observation end:** the last source timestamp after IST conversion is 23 November 2026 at 05:03:47 IST. Since this is after the 00:00–04:00 night service window, the 23 November store-night is counted. This yields 57 calendar nights from 28 September through 23 November, inclusive.
6. **Primary contribution and refund sensitivity:** the primary contribution calculation follows the explicit cost-sheet formula and does not separately subtract refunded GMV from the 22% gross-margin component. Since the cost sheet does not explicitly say how refunds should affect contribution, the report also provides a sensitivity where 22% of refunded GMV is deducted from night contribution.
7. **Experiment:** all assigned users are included in each group's denominator, including users with zero delivered night orders. Outcome is delivered night orders per assigned user since launch. The reported lift is an intent-to-treat usage metric, not profit lift.
8. **Dimension integrity:** delivered non-test orders are checked against customer, store and rider dimensions; standardized order city must match the store's standardized city.
9. **Inference:** the Welch test and bootstrap interval treat users as independent randomization units. The bootstrap is user-level, uses 3,000 resamples and a fixed seed. The p-value is supplementary; the randomized assignment design and data quality remain the basis for interpretation.

## Limitations

- The experiment analysis measures order frequency only. It does not estimate incremental contribution, discount cost, customer lifetime value or long-term retention.
- The break-even volume calculation holds current average variable contribution per order and fixed store-night costs constant. It is a static scenario, not a forecast.
- City-level contribution allocates each city's fixed store-night costs across all enabled stores in that city and the full observation window.
