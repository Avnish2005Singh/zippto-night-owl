"""Reusable data-cleaning and analysis pipeline for the Zippto Night Owl case."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json
import logging
import re

import numpy as np
import pandas as pd
from scipy import stats

LOG = logging.getLogger("zippto_night_owl")

LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00")
CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "mumbai": "Mumbai",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}
ORDER_REQUIRED = {
    "order_id", "customer_id", "store_id", "rider_id", "city", "created_at",
    "source_system", "status", "gmv", "discount", "delivery_fee",
    "promised_minutes", "delivered_minutes", "is_test",
}
DATA_FILES = [
    "orders.csv", "customers.csv", "stores.csv", "riders.csv",
    "experiment_assignment.csv", "cost_rider_by_hour.csv", "cost_sheet.json",
]


@dataclass
class AnalysisBundle:
    metrics: dict[str, Any]
    answers: list[dict[str, str]]
    city_net_gmv: pd.DataFrame
    city_night_contribution: pd.DataFrame
    experiment_summary: pd.DataFrame
    data_quality: dict[str, Any]
    launch_orders: pd.DataFrame


def normalize_city(value: Any) -> str:
    """Normalize known city aliases and reject unknown values."""
    if pd.isna(value):
        raise ValueError("City contains a null value.")
    key = str(value).strip().casefold()
    if key not in CITY_ALIASES:
        raise ValueError(f"Unknown city value: {value!r}")
    return CITY_ALIASES[key]


def parse_timestamp_ist(value: Any) -> pd.Timestamp:
    """Convert explicit UTC timestamps to naive IST; treat naive timestamps as IST."""
    if pd.isna(value):
        raise ValueError("created_at contains a null timestamp.")
    stamp = str(value).strip()
    parsed = pd.Timestamp(stamp)
    if parsed.tzinfo is not None:
        return parsed.tz_convert("Asia/Kolkata").tz_localize(None)
    return parsed


def load_inputs(data_dir: Path) -> dict[str, Any]:
    missing = [name for name in DATA_FILES if not (data_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing required dataset files: {', '.join(missing)}")

    orders = pd.read_csv(data_dir / "orders.csv")
    missing_columns = ORDER_REQUIRED - set(orders.columns)
    if missing_columns:
        raise ValueError(f"orders.csv is missing columns: {sorted(missing_columns)}")

    stores = pd.read_csv(data_dir / "stores.csv")
    assignments = pd.read_csv(data_dir / "experiment_assignment.csv")
    rider_costs = pd.read_csv(data_dir / "cost_rider_by_hour.csv")
    costs = json.loads((data_dir / "cost_sheet.json").read_text(encoding="utf-8"))

    return {
        "orders": orders,
        "customers": pd.read_csv(data_dir / "customers.csv"),
        "stores": stores,
        "riders": pd.read_csv(data_dir / "riders.csv"),
        "assignments": assignments,
        "rider_costs": rider_costs,
        "costs": costs,
    }


def clean_orders(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Normalize timestamps/cities, validate duplicate equivalence, and deduplicate."""
    frame = raw.copy()
    raw_rows = len(frame)
    utc_mask = frame["created_at"].astype(str).str.strip().str.endswith(("Z", "z"))
    utc_rows = int(utc_mask.sum())
    utc_rows_by_source = (
        frame.loc[utc_mask, "source_system"].value_counts().astype(int).to_dict()
        if "source_system" in frame.columns else {}
    )
    raw_city_values = frame["city"].astype(str).str.strip().value_counts().to_dict()

    frame["created_at_ist"] = frame["created_at"].map(parse_timestamp_ist)
    frame["city"] = frame["city"].map(normalize_city)
    normalized_city_counts = frame["city"].value_counts().to_dict()
    frame["is_test"] = frame["is_test"].map(
        lambda x: str(x).strip().casefold() in {"true", "1", "yes"}
        if isinstance(x, str) else bool(x)
    )

    duplicate_mask = frame["order_id"].duplicated(keep=False)
    duplicate_groups = frame.loc[duplicate_mask]
    invariant_columns = [
        "customer_id", "store_id", "rider_id", "city", "created_at_ist",
        "status", "gmv", "discount", "delivery_fee", "promised_minutes",
        "delivered_minutes", "is_test",
    ]
    conflicting = []
    for column in invariant_columns:
        if duplicate_groups.groupby("order_id")[column].nunique(dropna=False).gt(1).any():
            conflicting.append(column)
    if conflicting:
        raise ValueError(
            "Duplicate order IDs contain conflicting business values in: "
            + ", ".join(conflicting)
        )

    duplicate_rows_removed = int(frame["order_id"].duplicated(keep="first").sum())
    frame = frame.drop_duplicates("order_id", keep="first").copy()

    quality = {
        "raw_rows": int(raw_rows),
        "raw_utc_timestamp_rows": utc_rows,
        "utc_timestamp_rows_by_source_system": {
            str(k): int(v) for k, v in utc_rows_by_source.items()
        },
        "raw_city_spellings": {str(k): int(v) for k, v in raw_city_values.items()},
        "normalized_city_counts": {str(k): int(v) for k, v in normalized_city_counts.items()},
        "city_alias_spellings_standardized": sorted(
            spelling for spelling in raw_city_values
            if spelling.strip().casefold() not in {"bengaluru", "mumbai", "gurugram", "hyderabad"}
        ),
        "duplicate_order_ids": int(duplicate_groups["order_id"].nunique()),
        "duplicate_order_rows_removed": duplicate_rows_removed,
        "unique_rows_after_deduplication": int(len(frame)),
        "test_rows_after_deduplication": int(frame["is_test"].sum()),
        "status_counts_after_deduplication": {
            str(k): int(v) for k, v in frame["status"].value_counts().items()
        },
        "duplicate_business_conflicts": 0,
    }
    return frame, quality


def build_analysis(data: dict[str, Any], bootstrap_reps: int = 3000, seed: int = 20261224) -> AnalysisBundle:
    orders, quality = clean_orders(data["orders"])
    costs = data["costs"]
    stores = data["stores"].copy()
    stores["city"] = stores["city"].map(normalize_city)
    stores["night_enabled"] = stores["night_enabled"].map(
        lambda x: str(x).strip().casefold() in {"true", "1", "yes"}
        if isinstance(x, str) else bool(x)
    )

    rider_costs = data["rider_costs"].copy()
    if rider_costs["hour"].duplicated().any():
        raise ValueError("cost_rider_by_hour.csv contains duplicate hour values.")
    rider_cost_map = rider_costs.set_index("hour")["rider_cost_per_order"].to_dict()

    refunds = orders.loc[
        orders["status"].eq("REFUNDED") & ~orders["is_test"]
    ].copy()
    if not refunds["order_id"].str.endswith("-R").all():
        raise ValueError("Every REFUNDED row must use the documented '-R' order ID suffix.")
    refunds["original_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refund_by_order = refunds.groupby("original_order_id")["gmv"].sum().abs()

    delivered = orders.loc[
        orders["status"].eq("DELIVERED") & ~orders["is_test"]
    ].copy()
    delivered["refund_gmv"] = delivered["order_id"].map(refund_by_order).fillna(0.0)
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_gmv"]
    delivered["hour"] = delivered["created_at_ist"].dt.hour
    delivered["is_night"] = delivered["hour"].between(0, 3)
    delivered["is_on_time"] = delivered["delivered_minutes"].le(delivered["promised_minutes"])
    delivered["order_date"] = delivered["created_at_ist"].dt.normalize()
    delivered["rider_cost"] = delivered["hour"].map(rider_cost_map)
    if delivered["rider_cost"].isna().any():
        missing_hours = sorted(delivered.loc[delivered["rider_cost"].isna(), "hour"].unique())
        raise ValueError(f"Rider cost is missing for order hours: {missing_hours}")

    # Validate delivered-order foreign keys and store/city consistency.
    customer_ids = set(data["customers"]["customer_id"])
    store_ids = set(stores["store_id"])
    rider_ids = set(data["riders"]["rider_id"])
    missing_customers = set(delivered["customer_id"]) - customer_ids
    missing_stores = set(delivered["store_id"]) - store_ids
    missing_riders = set(delivered["rider_id"]) - rider_ids
    if missing_customers or missing_stores or missing_riders:
        raise ValueError(
            "Delivered-order dimension integrity failed: "
            f"{len(missing_customers)} missing customers, "
            f"{len(missing_stores)} missing stores, "
            f"{len(missing_riders)} missing riders."
        )
    if data["customers"]["customer_id"].duplicated().any():
        raise ValueError("customers.csv contains duplicate customer IDs.")
    if stores["store_id"].duplicated().any():
        raise ValueError("stores.csv contains duplicate store IDs.")
    if data["riders"]["rider_id"].duplicated().any():
        raise ValueError("riders.csv contains duplicate rider IDs.")
    delivered_store_cities = delivered[["store_id", "city"]].merge(
        stores[["store_id", "city"]].rename(columns={"city": "store_city"}),
        on="store_id", how="left", validate="many_to_one"
    )
    store_city_mismatches = int(
        (delivered_store_cities["city"] != delivered_store_cities["store_city"]).sum()
    )
    if store_city_mismatches:
        raise ValueError(f"{store_city_mismatches} delivered orders disagree with their store city.")

    gross_margin = float(costs["gross_margin_on_goods"])
    packaging_cost = float(costs["packaging_cost_per_order_inr"] if "packaging_cost_per_order_inr" in costs else costs["packaging_cost_per_order"])
    store_night_cost = float(
        costs["night_store_cost_per_store_per_night_inr"]
    )
    delivered["net_revenue"] = (
        gross_margin * (delivered["gmv"] - delivered["discount"])
        + delivered["delivery_fee"]
    )
    delivered["packaging_cost"] = packaging_cost
    delivered["variable_contribution"] = (
        delivered["net_revenue"] - delivered["rider_cost"] - delivered["packaging_cost"]
    )

    launch = delivered.loc[delivered["created_at_ist"].ge(LAUNCH_TS)].copy()
    night = launch.loc[launch["is_night"]].copy()
    day = launch.loc[~launch["is_night"]].copy()
    if launch.empty or night.empty or day.empty:
        raise ValueError("Launch cohort must contain both night and day delivered orders.")

    # Include every calendar night in the dataset's post-launch observation window.
    observation_end = orders.loc[orders["created_at_ist"].ge(LAUNCH_TS), "created_at_ist"].max().normalize()
    launch_dates = pd.date_range(LAUNCH_TS.normalize(), observation_end, freq="D")
    night_enabled_stores = stores.loc[stores["night_enabled"]].copy()
    store_nights = len(night_enabled_stores) * len(launch_dates)
    fixed_night_cost = store_nights * store_night_cost

    night_variable_total = float(night["variable_contribution"].sum())
    day_variable_total = float(day["variable_contribution"].sum())
    night_rider_total = float(night["rider_cost"].sum())
    day_rider_total = float(day["rider_cost"].sum())
    night_packaging_total = float(night["packaging_cost"].sum())
    day_packaging_total = float(day["packaging_cost"].sum())
    night_net_revenue_total = float(night["net_revenue"].sum())
    day_net_revenue_total = float(day["net_revenue"].sum())
    night_cm_total = night_variable_total - fixed_night_cost
    day_cm_total = day_variable_total
    night_cm_per_order = night_cm_total / len(night)
    day_cm_per_order = day_cm_total / len(day)

    # Refund-adjusted sensitivity: subtract the 22% gross-margin share of refunded GMV.
    night_refund_adjusted_cm = (
        night_variable_total - gross_margin * float(night["refund_gmv"].sum()) - fixed_night_cost
    ) / len(night)

    city_net_gmv = launch.groupby("city", as_index=False).agg(
        gross_gmv=("gmv", "sum"),
        refunded_gmv=("refund_gmv", "sum"),
    )
    city_net_gmv["net_gmv"] = city_net_gmv["gross_gmv"] - city_net_gmv["refunded_gmv"]
    city_net_gmv = city_net_gmv.sort_values("net_gmv", ascending=False).reset_index(drop=True)
    city_net_gmv.insert(0, "rank", np.arange(1, len(city_net_gmv) + 1))

    enabled_by_city = night_enabled_stores.groupby("city").size()
    city_night = night.groupby("city", as_index=False).agg(
        night_orders=("order_id", "size"),
        variable_contribution=("variable_contribution", "sum"),
    )
    city_night["night_enabled_stores"] = city_night["city"].map(enabled_by_city).fillna(0).astype(int)
    city_night["store_nights"] = city_night["night_enabled_stores"] * len(launch_dates)
    city_night["fixed_store_cost"] = city_night["store_nights"] * store_night_cost
    city_night["contribution_total"] = city_night["variable_contribution"] - city_night["fixed_store_cost"]
    city_night["contribution_per_order"] = city_night["contribution_total"] / city_night["night_orders"]
    city_night = city_night.sort_values("contribution_per_order").reset_index(drop=True)

    night_customers = night.groupby("customer_id").size()
    repeat_customers = int(night_customers.ge(2).sum())
    night_customer_count = int(night_customers.size)
    repeat_rate = repeat_customers / night_customer_count * 100

    assignments = data["assignments"].copy()
    if assignments["customer_id"].duplicated().any():
        raise ValueError("experiment_assignment.csv must contain one row per assigned customer.")
    if not set(assignments["experiment_group"].unique()).issubset({"free_delivery", "control"}):
        raise ValueError("Unexpected experiment_group value.")
    customer_night_counts = night.groupby("customer_id").size().rename("night_orders")
    experiment_users = assignments.set_index("customer_id").join(customer_night_counts).fillna({"night_orders": 0})
    experiment_users["night_orders"] = experiment_users["night_orders"].astype(int)
    exp_summary = experiment_users.groupby("experiment_group").agg(
        assigned_users=("night_orders", "size"),
        night_orders=("night_orders", "sum"),
        night_orders_per_user=("night_orders", "mean"),
    ).reset_index()

    exp_lookup = exp_summary.set_index("experiment_group")
    free_mean = float(exp_lookup.loc["free_delivery", "night_orders_per_user"])
    control_mean = float(exp_lookup.loc["control", "night_orders_per_user"])
    lift = (free_mean / control_mean - 1) * 100
    absolute_lift = free_mean - control_mean

    # User-level Welch test and deterministic nonparametric bootstrap for relative lift.
    free_values = experiment_users.loc[
        experiment_users.index.isin(assignments.loc[assignments["experiment_group"].eq("free_delivery"), "customer_id"]),
        "night_orders",
    ].to_numpy(dtype=float)
    control_values = experiment_users.loc[
        experiment_users.index.isin(assignments.loc[assignments["experiment_group"].eq("control"), "customer_id"]),
        "night_orders",
    ].to_numpy(dtype=float)
    welch = stats.ttest_ind(free_values, control_values, equal_var=False)
    rng = np.random.default_rng(seed)
    boot_lifts = np.empty(bootstrap_reps, dtype=float)
    boot_diffs = np.empty(bootstrap_reps, dtype=float)
    for i in range(bootstrap_reps):
        f_mean = rng.choice(free_values, size=len(free_values), replace=True).mean()
        c_mean = rng.choice(control_values, size=len(control_values), replace=True).mean()
        boot_lifts[i] = (f_mean / c_mean - 1) * 100
        boot_diffs[i] = f_mean - c_mean
    lift_ci = np.quantile(boot_lifts, [0.025, 0.975])
    diff_ci = np.quantile(boot_diffs, [0.025, 0.975])

    # Basic reconciliation and referential-integrity checks.
    delivered_ids = set(delivered["order_id"])
    refund_ids = set(refunds["original_order_id"])
    matched_refund_ids = delivered_ids.intersection(refund_ids)
    unmatched_refund_ids = refund_ids - delivered_ids
    quality.update({
        "delivered_orders_cleaned_all_weeks": int(len(delivered)),
        "test_orders_excluded": int(orders["is_test"].sum()),
        "non_delivered_non_test_rows_excluded": int(
            (~orders["is_test"] & ~orders["status"].eq("DELIVERED")).sum()
        ),
        "unique_refund_rows": int(len(refunds)),
        "refund_rows_linked_to_delivered_orders": int(len(matched_refund_ids)),
        "refund_original_ids_without_delivered_order": int(len(unmatched_refund_ids)),
        "delivered_rows_missing_promised_minutes": int(delivered["promised_minutes"].isna().sum()),
        "delivered_rows_missing_delivered_minutes": int(delivered["delivered_minutes"].isna().sum()),
        "unknown_city_values": 0,
        "delivered_customer_dimension_misses": int(len(missing_customers)),
        "delivered_store_dimension_misses": int(len(missing_stores)),
        "delivered_rider_dimension_misses": int(len(missing_riders)),
        "delivered_store_city_mismatches": store_city_mismatches,
        "experiment_assigned_users_missing_from_customer_dimension": int(
            len(set(assignments["customer_id"]) - customer_ids)
        ),
        "total_refunded_gmv_inr": float(refunds["gmv"].abs().sum()),
        "experiment_assigned_users": int(assignments["customer_id"].nunique()),
        "experiment_unassigned_customers_with_night_orders": int(
            len(set(night["customer_id"]) - set(assignments["customer_id"]))
        ),
        "observation_end_date_ist": observation_end.date().isoformat(),
    })

    variable_cm_per_order = night_variable_total / len(night)
    required_orders = fixed_night_cost / variable_cm_per_order if variable_cm_per_order > 0 else None
    required_volume_lift = (required_orders / len(night) - 1) * 100 if required_orders else None

    metrics = {
        "raw_rows": int(len(data["orders"])),
        "unique_rows_after_deduplication": int(len(orders)),
        "delivered_orders_cleaned_all_weeks": int(len(delivered)),
        "duplicate_order_rows_removed": int(quality["duplicate_order_rows_removed"]),
        "raw_utc_timestamp_rows": int(quality["raw_utc_timestamp_rows"]),
        "since_launch_delivered_orders": int(len(launch)),
        "night_orders_since_launch": int(len(night)),
        "day_orders_since_launch": int(len(day)),
        "night_order_share_pct": float(len(night) / len(launch) * 100),
        "night_aov_gmv_inr": float(night["gmv"].mean()),
        "day_aov_gmv_inr": float(day["gmv"].mean()),
        "night_on_time_pct": float(night["is_on_time"].mean() * 100),
        "day_on_time_pct": float(day["is_on_time"].mean() * 100),
        "night_contribution_per_order_inr": float(night_cm_per_order),
        "day_contribution_per_order_inr": float(day_cm_per_order),
        "night_contribution_refund_adjusted_sensitivity_inr": float(night_refund_adjusted_cm),
        "night_variable_contribution_per_order_inr": float(variable_cm_per_order),
        "night_net_revenue_total_inr": night_net_revenue_total,
        "night_rider_cost_total_inr": night_rider_total,
        "night_packaging_cost_total_inr": night_packaging_total,
        "night_variable_contribution_total_inr": night_variable_total,
        "night_fixed_store_cost_inr": float(fixed_night_cost),
        "night_fixed_store_cost_per_order_inr": float(fixed_night_cost / len(night)),
        "night_contribution_total_inr": float(night_cm_total),
        "day_net_revenue_total_inr": day_net_revenue_total,
        "day_rider_cost_total_inr": day_rider_total,
        "day_packaging_cost_total_inr": day_packaging_total,
        "day_variable_contribution_total_inr": day_variable_total,
        "day_contribution_total_inr": float(day_cm_total),
        "night_store_count": int(len(night_enabled_stores)),
        "night_counted_calendar_nights": int(len(launch_dates)),
        "night_store_nights_including_zero_order": int(store_nights),
        "night_customers": night_customer_count,
        "night_repeat_customers": repeat_customers,
        "night_repeat_rate_pct": float(repeat_rate),
        "night_refund_rate_pct": float(night["refund_gmv"].sum() / night["gmv"].sum() * 100),
        "day_refund_rate_pct": float(day["refund_gmv"].sum() / day["gmv"].sum() * 100),
        "worst_city_night_contribution": str(city_night.iloc[0]["city"]),
        "experiment_free_assigned_users": int(exp_lookup.loc["free_delivery", "assigned_users"]),
        "experiment_free_night_orders": int(exp_lookup.loc["free_delivery", "night_orders"]),
        "experiment_free_orders_per_user": free_mean,
        "experiment_control_assigned_users": int(exp_lookup.loc["control", "assigned_users"]),
        "experiment_control_night_orders": int(exp_lookup.loc["control", "night_orders"]),
        "experiment_control_orders_per_user": control_mean,
        "experiment_absolute_orders_per_user_lift": float(absolute_lift),
        "experiment_lift_pct": float(lift),
        "experiment_lift_bootstrap_95ci_low_pct": float(lift_ci[0]),
        "experiment_lift_bootstrap_95ci_high_pct": float(lift_ci[1]),
        "experiment_difference_bootstrap_95ci_low": float(diff_ci[0]),
        "experiment_difference_bootstrap_95ci_high": float(diff_ci[1]),
        "experiment_welch_t_statistic": float(welch.statistic),
        "experiment_welch_p_value": float(welch.pvalue),
        "break_even_night_orders_at_current_variable_margin": float(required_orders) if required_orders else None,
        "additional_night_orders_to_break_even": float(required_orders - len(night)) if required_orders else None,
        "required_night_order_volume_increase_pct": float(required_volume_lift) if required_volume_lift else None,
        "gross_margin_on_goods": gross_margin,
        "packaging_cost_per_order_inr": packaging_cost,
        "night_store_cost_per_store_per_night_inr": store_night_cost,
        "observation_end_timestamp_ist": orders.loc[
            orders["created_at_ist"].ge(LAUNCH_TS), "created_at_ist"
        ].max().isoformat(),
    }

    def inr(value: float) -> str:
        return f"-₹{abs(value):,.2f}" if value < 0 else f"₹{value:,.2f}"

    answers = [
        {"number": "1", "question": "Delivered orders after cleaning (all 16 weeks)", "answer": f"{len(delivered):,}", "query": "Q1 — query_appendix.md#q1"},
        {"number": "2", "question": "Net GMV by city since launch (ranked)", "answer": "; ".join(f"{r.city}: ₹{r.net_gmv:,.2f}" for r in city_net_gmv.itertuples()), "query": "Q2 — query_appendix.md#q2"},
        {"number": "3", "question": "Night share of delivered orders since launch", "answer": f"{metrics['night_order_share_pct']:.2f}%", "query": "Q3 — query_appendix.md#q3"},
        {"number": "4", "question": "Average GMV: night / day", "answer": f"₹{metrics['night_aov_gmv_inr']:,.2f} / ₹{metrics['day_aov_gmv_inr']:,.2f}", "query": "Q4 — query_appendix.md#q4"},
        {"number": "5", "question": "On-time delivery: night / day", "answer": f"{metrics['night_on_time_pct']:.2f}% / {metrics['day_on_time_pct']:.2f}%", "query": "Q5 — query_appendix.md#q5"},
        {"number": "6", "question": "Contribution margin/order: night / day", "answer": f"{inr(night_cm_per_order)} / {inr(day_cm_per_order)}", "query": "Q6 — query_appendix.md#q6"},
        {"number": "7", "question": "City with most negative night contribution/order", "answer": f"{city_night.iloc[0]['city']} ({inr(float(city_night.iloc[0]['contribution_per_order']))}/order)", "query": "Q7 — query_appendix.md#q7"},
        {"number": "8", "question": "Night repeat rate", "answer": f"{repeat_rate:.2f}% ({repeat_customers:,}/{night_customer_count:,} customers)", "query": "Q8 — query_appendix.md#q8"},
        {"number": "9", "question": "Refund rate: night / day", "answer": f"{metrics['night_refund_rate_pct']:.2f}% / {metrics['day_refund_rate_pct']:.2f}%", "query": "Q9 — query_appendix.md#q9"},
        {"number": "10", "question": "Duplicate order rows removed", "answer": f"{quality['duplicate_order_rows_removed']:,}", "query": "Q10 — query_appendix.md#q10"},
        {"number": "11", "question": "Raw rows with UTC-stamped timestamps", "answer": f"{quality['raw_utc_timestamp_rows']:,}", "query": "Q11 — query_appendix.md#q11"},
        {"number": "12", "question": "Night orders/user: free / control; relative lift", "answer": f"{free_mean:.4f} / {control_mean:.4f}; +{lift:.2f}% (95% bootstrap CI {lift_ci[0]:.2f}% to {lift_ci[1]:.2f}%)", "query": "Q12 — query_appendix.md#q12"},
    ]

    return AnalysisBundle(
        metrics=metrics,
        answers=answers,
        city_net_gmv=city_net_gmv,
        city_night_contribution=city_night,
        experiment_summary=exp_summary,
        data_quality=quality,
        launch_orders=launch,
    )


def write_outputs(bundle: AnalysisBundle, output_dir: Path, bootstrap_reps: int, seed: int) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    m = bundle.metrics
    (output_dir / "metrics.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    (output_dir / "data_quality.json").write_text(json.dumps(bundle.data_quality, indent=2), encoding="utf-8")
    pd.DataFrame(bundle.answers).to_csv(output_dir / "answers_table.csv", index=False)
    bundle.city_net_gmv.to_csv(output_dir / "city_net_gmv.csv", index=False)
    bundle.city_night_contribution.to_csv(output_dir / "city_night_contribution.csv", index=False)
    bundle.experiment_summary.to_csv(output_dir / "experiment_summary.csv", index=False)

    unit_economics = pd.DataFrame([
        {"Metric": "Delivered orders", "Night": m["night_orders_since_launch"], "Day": m["day_orders_since_launch"]},
        {"Metric": "Net revenue (INR)", "Night": m["night_net_revenue_total_inr"], "Day": m["day_net_revenue_total_inr"]},
        {"Metric": "Rider cost (INR)", "Night": m["night_rider_cost_total_inr"], "Day": m["day_rider_cost_total_inr"]},
        {"Metric": "Packaging cost (INR)", "Night": m["night_packaging_cost_total_inr"], "Day": m["day_packaging_cost_total_inr"]},
        {"Metric": "Variable contribution (INR)", "Night": m["night_variable_contribution_total_inr"], "Day": m["day_variable_contribution_total_inr"]},
        {"Metric": "Fixed night store cost (INR)", "Night": m["night_fixed_store_cost_inr"], "Day": 0.0},
        {"Metric": "Total contribution (INR)", "Night": m["night_contribution_total_inr"], "Day": m["day_contribution_total_inr"]},
        {"Metric": "Contribution per order (INR)", "Night": m["night_contribution_per_order_inr"], "Day": m["day_contribution_per_order_inr"]},
    ])
    unit_economics.to_csv(output_dir / "unit_economics.csv", index=False)

    takeaways = [
        "# Business takeaways",
        "",
        f"- Night demand represents **{m['night_order_share_pct']:.2f}%** of delivered orders since launch.",
        f"- Night contribution is **-₹{abs(m['night_contribution_per_order_inr']):.2f} per order**, compared with **₹{m['day_contribution_per_order_inr']:.2f}** during the day.",
        f"- Free delivery increases night orders per assigned user by **{m['experiment_lift_pct']:.2f}%** (95% bootstrap interval {m['experiment_lift_bootstrap_95ci_low_pct']:.2f}% to {m['experiment_lift_bootstrap_95ci_high_pct']:.2f}%).",
        f"- **{m['worst_city_night_contribution']}** has the most negative city-level night contribution per order.",
        f"- At unchanged unit variable contribution and fixed store-night costs, break-even requires approximately **{m['break_even_night_orders_at_current_variable_margin']:,.0f}** night orders over the same window.",
        "",
        "This is descriptive business analysis. The experiment's order lift is not a profit lift; incremental discounts and fulfilment costs must also be considered.",
        "",
    ]
    (output_dir / "business_takeaways.md").write_text("\n".join(takeaways), encoding="utf-8")

    sql_path = Path(__file__).resolve().parents[2] / "sql" / "answers.sql"
    if sql_path.exists():
        sql_text = sql_path.read_text(encoding="utf-8")
        markers = list(re.finditer(r"(?m)^-- Q(\d+)[.:].*$", sql_text))
        appendix = ["# SQL query appendix", "", "Complete PostgreSQL query text used for the 12 answers."]
        for index, marker in enumerate(markers):
            query_number = marker.group(1)
            end = markers[index + 1].start() if index + 1 < len(markers) else len(sql_text)
            query_text = sql_text[marker.start():end].strip()
            appendix += [f'\n<a id="q{query_number}"></a>', f"## Q{query_number}", "", "```sql", query_text, "```", ""]
        (output_dir / "query_appendix.md").write_text("\n".join(appendix), encoding="utf-8")

    manifest = {
        "dataset": "Zippto Night Owl v1.1",
        "launch_start_ist": LAUNCH_TS.isoformat(),
        "observation_end_timestamp_ist": m["observation_end_timestamp_ist"],
        "bootstrap_repetitions": int(bootstrap_reps),
        "random_seed": int(seed),
        "currency": "INR",
        "night_definition_ist": "00:00 <= local hour < 04:00",
        "generated_by": "zippto_night_owl.pipeline",
    }
    (output_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    table = [
        "# Zippto Night Owl — Answers to the 12 Business Questions",
        "",
        "| # | Business question | Answer | Query |",
        "|---:|---|---|---|",
    ]
    for row in bundle.answers:
        table.append(
            f"| {row['number']} | {row['question']} | {row['answer']} | [Q{row['number']}](query_appendix.md#q{row['number']}) |"
        )
    table += [
        "",
        "## Query text",
        "",
        "The full SQL for each question is reproduced in [the query appendix](query_appendix.md); the source query file is `sql/answers.sql`.",
        "",
        "## Calculation notes",
        "",
        "- Analysis population: deduplicated, non-test, delivered orders only.",
        "- Night is 00:00–03:59 IST; all other hours are day.",
        "- Launch cohort begins 28 September 2026, 00:00 IST.",
        "- Refunds are linked to the original delivered order by removing the `-R` suffix.",
        "- Net GMV is gross GMV less linked refunded GMV.",
        "- Contribution follows the supplied cost sheet: `22% × (GMV − discount) + delivery fee − rider cost − packaging`.",
        f"- Night fixed store cost: {m['night_store_count']} enabled stores × {m['night_counted_calendar_nights']} calendar nights × ₹{m['night_store_cost_per_store_per_night_inr']:,.0f} = ₹{m['night_fixed_store_cost_inr']:,.2f}. Zero-order store-nights are included.",
        "- The primary contribution calculation follows the explicit cost-sheet formula. A separate refund-adjusted sensitivity is reported in `metrics.json` because the cost sheet does not explicitly state how refunds affect the 22% gross-margin component.",
        f"- Observation cutoff is {m['observation_end_timestamp_ist']} IST. The final timestamp is after 04:00, so the final calendar night is included in the fixed-store-cost window.",
        "- Experiment denominator includes all assigned users, including users with zero delivered night orders.",
        f"- Bootstrap settings: {bootstrap_reps:,} user-level resamples; random seed {seed}.",
        "",
        "## Experiment interpretation",
        "",
        f"- Free-delivery group: {m['experiment_free_orders_per_user']:.4f} night orders per assigned user.",
        f"- Control group: {m['experiment_control_orders_per_user']:.4f} night orders per assigned user.",
        f"- Relative lift: {m['experiment_lift_pct']:.2f}% (95% bootstrap CI: {m['experiment_lift_bootstrap_95ci_low_pct']:.2f}% to {m['experiment_lift_bootstrap_95ci_high_pct']:.2f}%).",
        f"- Welch two-sample test p-value: {m['experiment_welch_p_value']:.3g}. This is evidence of a difference in order frequency, not proof of profit lift.",
        "",
        "## Unit-economics interpretation",
        "",
        f"- Night contribution is -₹{abs(m['night_contribution_per_order_inr']):.2f} per order versus ₹{m['day_contribution_per_order_inr']:.2f} during the day.",
        f"- At current average variable contribution of ₹{m['night_variable_contribution_per_order_inr']:.2f} per night order and unchanged fixed store-night costs, estimated break-even volume is about {m['break_even_night_orders_at_current_variable_margin']:,.0f} night orders over the same observation window (+{m['required_night_order_volume_increase_pct']:.1f}% versus current volume). This is a simple static scenario, not a forecast.",
        f"- Refund-adjusted night contribution sensitivity: -₹{abs(m['night_contribution_refund_adjusted_sensitivity_inr']):.2f} per order.",
        "",
        "## Business recommendation",
        "",
        "Continue Night Owl as a controlled optimization experiment, not as a scaled rollout. Demand and order-frequency lift are real signals, but night contribution is negative after fixed store-night costs. Prioritize Hyderabad and Gurugram for store utilization and rider-cost diagnosis. Test delivery-fee and minimum-basket changes, and evaluate them on incremental contribution—not order volume alone.",
        "",
    ]
    (output_dir / "answers.md").write_text("\n".join(table), encoding="utf-8")

def create_charts(bundle: AnalysisBundle, output_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    gmv = bundle.city_net_gmv.sort_values("net_gmv")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(gmv["city"], gmv["net_gmv"] / 1_000_000)
    ax.set_xlabel("Net GMV (₹ million)")
    ax.set_title("Net GMV by city since launch")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_dir / "city_net_gmv.png", dpi=180)
    plt.close(fig)

    cm = bundle.city_night_contribution.sort_values("contribution_per_order")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(cm["city"], cm["contribution_per_order"])
    ax.axvline(0, linewidth=1)
    ax.set_xlabel("Contribution margin per night order (₹)")
    ax.set_title("Night contribution margin by city")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_dir / "night_contribution_by_city.png", dpi=180)
    plt.close(fig)

    exp = bundle.experiment_summary.set_index("experiment_group").loc[["control", "free_delivery"]]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.bar(["Control", "Free delivery"], exp["night_orders_per_user"])
    ax.set_ylabel("Night orders per assigned user")
    ax.set_title(f"Free-delivery experiment: +{bundle.metrics['experiment_lift_pct']:.2f}% lift")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_dir / "experiment_lift.png", dpi=180)
    plt.close(fig)


def run_pipeline(
    data_dir: Path,
    output_dir: Path,
    bootstrap_reps: int = 3000,
    seed: int = 20261224,
    generate_reports: bool = True,
) -> AnalysisBundle:
    data = load_inputs(data_dir)
    bundle = build_analysis(data, bootstrap_reps=bootstrap_reps, seed=seed)
    write_outputs(bundle, output_dir, bootstrap_reps=bootstrap_reps, seed=seed)
    create_charts(bundle, output_dir)
    if generate_reports:
        from .artifacts import build_all_reports
        build_all_reports(output_dir, output_dir.parent / "reports")
    return bundle
