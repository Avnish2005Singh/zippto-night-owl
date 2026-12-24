# SQL query appendix

Complete PostgreSQL query text used for the 12 answers.

<a id="q1"></a>
## Q1

```sql
-- Q1. Clean delivered orders, all 16 weeks.
SELECT COUNT(*) AS delivered_orders
FROM cleaned_delivered_orders;
```


<a id="q2"></a>
## Q2

```sql
-- Q2. Net GMV by city since launch, ranked.
SELECT city,
       SUM(gmv) - SUM(COALESCE(refund_gmv, 0)) AS net_gmv_inr
FROM launch_orders
GROUP BY city
ORDER BY net_gmv_inr DESC;
```


<a id="q3"></a>
## Q3

```sql
-- Q3. Share of orders since launch that are night orders.
SELECT
    100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*) AS night_order_share_pct
FROM launch_orders;
```


<a id="q4"></a>
## Q4

```sql
-- Q4. Average order value (GMV), night and day.
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS daypart,
    AVG(gmv) AS average_order_value_inr
FROM launch_orders
GROUP BY 1
ORDER BY 1;
```


<a id="q5"></a>
## Q5

```sql
-- Q5. On-time delivery percentage, night and day.
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS daypart,
    100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END)
        AS on_time_pct
FROM launch_orders
GROUP BY 1
ORDER BY 1;
```


<a id="q6"></a>
## Q6

```sql
-- Q6. Contribution margin per order, night and day.
-- The fixed night-store cost includes all enabled store-nights, even when
-- a store had zero orders. analysis_calendar contains every calendar date
-- in the observation window (28 Sep 2026 through 23 Nov 2026, inclusive).
WITH fixed_cost AS (
    SELECT COUNT(*) * (SELECT COUNT(*) FROM analysis_calendar) * 2300.0
        AS total_night_store_cost
    FROM night_enabled_stores
)
SELECT
    (
        SUM(net_revenue - rider_cost - packaging_cost) FILTER (WHERE is_night)
        - MAX(f.total_night_store_cost)
    ) / COUNT(*) FILTER (WHERE is_night) AS night_contribution_per_order_inr,
    AVG(net_revenue - rider_cost - packaging_cost) FILTER (WHERE NOT is_night)
        AS day_contribution_per_order_inr
FROM launch_orders
CROSS JOIN fixed_cost f;
```


<a id="q7"></a>
## Q7

```sql
-- Q7. City with the most negative contribution margin per night order.
WITH city_store_cost AS (
    SELECT s.city,
           COUNT(*) * (SELECT COUNT(*) FROM analysis_calendar) * 2300.0
               AS city_night_store_cost
    FROM night_enabled_stores s
    GROUP BY s.city
)
SELECT o.city,
       (
           SUM(o.net_revenue - o.rider_cost - o.packaging_cost)
           - c.city_night_store_cost
       ) / COUNT(*) AS night_contribution_per_order_inr
FROM launch_orders o
JOIN city_store_cost c USING (city)
WHERE o.is_night
GROUP BY o.city, c.city_night_store_cost
ORDER BY night_contribution_per_order_inr ASC
LIMIT 1;
```


<a id="q8"></a>
## Q8

```sql
-- Q8. Night repeat rate among customers with >=1 night order.
WITH customer_night_orders AS (
    SELECT customer_id, COUNT(*) AS night_order_count
    FROM launch_orders
    WHERE is_night
    GROUP BY customer_id
)
SELECT
    100.0 * COUNT(*) FILTER (WHERE night_order_count >= 2) / COUNT(*)
        AS night_repeat_rate_pct
FROM customer_night_orders;
```


<a id="q9"></a>
## Q9

```sql
-- Q9. Refunded GMV as a percentage of GMV, night and day.
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS daypart,
    100.0 * SUM(COALESCE(refund_gmv, 0)) / SUM(gmv) AS refund_rate_pct
FROM launch_orders
GROUP BY 1
ORDER BY 1;
```


<a id="q10"></a>
## Q10

```sql
-- Q10. Duplicate order rows removed.
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;
```


<a id="q11"></a>
## Q11

```sql
-- Q11. Raw rows with timestamps explicitly stamped in UTC.
SELECT COUNT(*) AS utc_timestamp_rows
FROM raw_orders
WHERE created_at LIKE '%Z';
```


<a id="q12"></a>
## Q12

```sql
-- Q12. Night orders per assigned user and free-delivery lift.
-- All assigned users are retained in the denominator, including zero-order users.
WITH customer_night_orders AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM launch_orders
    WHERE is_night
    GROUP BY customer_id
),
group_metrics AS (
    SELECT a.experiment_group,
           COUNT(DISTINCT a.customer_id) AS assigned_users,
           SUM(COALESCE(n.night_orders, 0)) AS night_orders,
           SUM(COALESCE(n.night_orders, 0))::numeric
               / COUNT(DISTINCT a.customer_id) AS night_orders_per_user
    FROM experiment_assignment a
    LEFT JOIN customer_night_orders n USING (customer_id)
    GROUP BY a.experiment_group
),
pivoted AS (
    SELECT
        MAX(night_orders_per_user) FILTER (WHERE experiment_group = 'free_delivery')
            AS free_delivery_orders_per_user,
        MAX(night_orders_per_user) FILTER (WHERE experiment_group = 'control')
            AS control_orders_per_user,
        MAX(assigned_users) FILTER (WHERE experiment_group = 'free_delivery')
            AS free_delivery_assigned_users,
        MAX(assigned_users) FILTER (WHERE experiment_group = 'control')
            AS control_assigned_users,
        MAX(night_orders) FILTER (WHERE experiment_group = 'free_delivery')
            AS free_delivery_night_orders,
        MAX(night_orders) FILTER (WHERE experiment_group = 'control')
            AS control_night_orders
    FROM group_metrics
)
SELECT *,
       100.0 * (
           free_delivery_orders_per_user / control_orders_per_user - 1
       ) AS free_delivery_lift_pct
FROM pivoted;
```
