# Decision memo: Zippto Night Owl

## Decision

**Continue as a controlled optimization experiment; do not scale the current operating model unchanged.**

## Evidence

- Night orders are 16.89% of delivered orders since launch.
- Night AOV is ₹475.08 versus ₹575.30 during the day.
- Night on-time delivery is 80.31% versus 66.58% during the day.
- Night contribution is -₹22.78 per order after allocating fixed store-night costs, versus +₹97.17 during the day.
- Hyderabad has the most negative city-level night contribution at -₹53.96 per night order, followed by Gurugram at -₹52.41.
- Free delivery is associated with +14.85% night orders per assigned user (95% bootstrap interval: +10.38% to +19.77%; Welch p-value 1.66e-10).

## What this means

The service appears to create incremental usage, but the economics do not support scaling without changes. Night service has lower AOV, and fixed store-night costs are material. Delivery performance is better at night, so the loss is not explained by on-time performance alone.

The free-delivery experiment supports a causal interpretation of order-frequency impact under the random assignment design, subject to standard experiment integrity assumptions. It does not show that free delivery improves profit.

## Break-even scenario

Current night variable contribution averages ₹48.71 per order. Fixed night store cost is ₹2,097,600 over 912 enabled store-nights. At unchanged variable contribution and fixed costs, approximately 43,063 night orders are required to break even over the same period, 46.8% above current volume. This is a static scenario, not a forecast; marginal rider and fulfilment costs may change with volume.

## Recommended next steps

1. Diagnose Hyderabad and Gurugram store-night utilization and rider cost.
2. Test delivery-fee and minimum-basket thresholds by city or customer segment.
3. Reduce fixed store-night footprint where demand is consistently weak, while preserving service coverage where utilization is strong.
4. Evaluate future experiments on incremental contribution per assigned user, not order count alone.
5. Extend the observation window and measure repeat behaviour by cohort before making a long-term habit claim.

## Caveats

The main contribution calculation follows the explicit cost-sheet formula. A separate sensitivity that deducts the gross-margin share of refunds yields -₹25.62 per night order. The source does not explicitly specify refund treatment inside the contribution formula, so both views should be visible to decision-makers.
