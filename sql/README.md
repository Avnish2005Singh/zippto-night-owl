# SQL query pack

`answers.sql` contains the PostgreSQL query equivalents for all 12 questions.

The authoritative, executable end-to-end data preparation is the Python pipeline. It computes these logical staging objects and derived fields. To execute `answers.sql` in PostgreSQL, materialize them as views/tables from the supplied source files and the documented cleaning rules:

- `raw_orders`: original `orders.csv` rows, before deduplication.
- `cleaned_delivered_orders`: deduplicated, city-normalized, IST-normalized, non-test delivered orders for the full 16-week period.
- `launch_orders`: `cleaned_delivered_orders` filtered to `created_at_ist >= 2026-09-28 00:00 IST`, with `is_night`, `refund_gmv`, `net_revenue`, `rider_cost`, and `packaging_cost` fields.
- `night_enabled_stores`: stores with `night_enabled = TRUE`, with standardized city names.
- `analysis_calendar`: one row per calendar date in the observation window, inclusive of 28 September 2026 through 23 November 2026.
- `experiment_assignment`: original assignment table, one row per assigned customer.

The SQL file is intended as a query reference against those prepared staging objects; the Python pipeline is the fully executable source-to-results implementation. The contribution query uses the cost-sheet net-revenue definition and allocates fixed night-store costs across all enabled store-nights, including zero-order nights.
