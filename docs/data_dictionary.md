# Data dictionary

## Source files

| File | Grain | Purpose |
|---|---|---|
| `orders.csv` | Raw order/refund row | Transactions, status, timestamp, GMV, discount, fee and delivery performance |
| `customers.csv` | Customer | Customer dimension |
| `stores.csv` | Store | City and night-enabled flag |
| `riders.csv` | Rider | Rider dimension |
| `experiment_assignment.csv` | Assigned customer | Free-delivery/control randomization |
| `cost_rider_by_hour.csv` | Local hour | Rider cost per order by hour |
| `cost_sheet.json` | Cost assumptions | Goods gross margin, packaging and fixed night-store costs |
| `questions.md` | Exercise | The 12 business questions and definitions |

## Important order fields

| Field | Meaning |
|---|---|
| `order_id` | Unique transaction identifier; refund rows append `-R` |
| `customer_id` | Customer key |
| `store_id` | Fulfilment store key |
| `rider_id` | Rider key |
| `city` | Raw city spelling; standardized by pipeline |
| `created_at` | Mixed UTC-stamped and naive IST timestamp |
| `source_system` | Source label; helps explain timestamp mix |
| `status` | `DELIVERED`, `REFUNDED` or `CANCELLED` |
| `gmv` | Gross merchandise value; refund rows carry negative GMV |
| `discount` | Order discount |
| `delivery_fee` | Realized delivery fee |
| `promised_minutes` | Promised delivery duration |
| `delivered_minutes` | Actual delivery duration for delivered orders |
| `is_test` | Test-order flag |

## Derived fields

| Field | Definition |
|---|---|
| `created_at_ist` | Parsed local timestamp after UTC conversion where applicable |
| `is_night` | `created_at_ist` hour is between 0 and 3 inclusive |
| `refund_gmv` | Positive refunded GMV linked to the original delivered order |
| `net_gmv` | `gmv - refund_gmv` |
| `net_revenue` | `0.22 * (gmv - discount) + delivery_fee` |
| `packaging_cost` | Fixed packaging cost per order from the cost sheet |
| `variable_contribution` | `net_revenue - rider_cost - packaging_cost` |

All currency fields are INR.
