from __future__ import annotations

import json
import sys
import unittest
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zippto_night_owl.pipeline import (  # noqa: E402
    clean_orders,
    normalize_city,
    parse_timestamp_ist,
    run_pipeline,
)


class UnitTests(unittest.TestCase):
    def test_utc_timestamp_converts_to_ist(self):
        self.assertEqual(
            parse_timestamp_ist("2026-09-27T18:30:00Z"),
            pd.Timestamp("2026-09-28 00:00:00"),
        )

    def test_naive_timestamp_is_already_ist(self):
        self.assertEqual(
            parse_timestamp_ist("2026-09-28 00:00:00"),
            pd.Timestamp("2026-09-28 00:00:00"),
        )

    def test_city_aliases_are_standardized(self):
        self.assertEqual(normalize_city("BLR"), "Bengaluru")
        self.assertEqual(normalize_city("Bangalore"), "Bengaluru")
        self.assertEqual(normalize_city("Hyd"), "Hyderabad")
        self.assertEqual(normalize_city("gurgaon"), "Gurugram")

    def test_unknown_city_is_not_silently_dropped(self):
        with self.assertRaises(ValueError):
            normalize_city("Unknown City")

    def test_duplicate_order_rows_are_removed_after_timestamp_normalization(self):
        raw = pd.DataFrame({
            "order_id": ["A1", "A1"],
            "customer_id": ["C1", "C1"],
            "store_id": ["S1", "S1"],
            "rider_id": ["R1", "R1"],
            "city": ["Mumbai", "mumbai"],
            "created_at": ["2026-09-27T18:30:00Z", "2026-09-28 00:00:00"],
            "source_system": ["legacy_pos", "app"],
            "status": ["DELIVERED", "DELIVERED"],
            "gmv": [100.0, 100.0],
            "discount": [0.0, 0.0],
            "delivery_fee": [10.0, 10.0],
            "promised_minutes": [10, 10],
            "delivered_minutes": [9, 9],
            "is_test": [False, False],
        })
        cleaned, quality = clean_orders(raw)
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(quality["duplicate_order_rows_removed"], 1)
        self.assertEqual(cleaned.iloc[0]["created_at_ist"], pd.Timestamp("2026-09-28 00:00:00"))

    def test_conflicting_duplicate_rows_raise_error(self):
        raw = pd.DataFrame({
            "order_id": ["A1", "A1"],
            "customer_id": ["C1", "C1"],
            "store_id": ["S1", "S1"],
            "rider_id": ["R1", "R1"],
            "city": ["Mumbai", "Mumbai"],
            "created_at": ["2026-09-28 00:00:00", "2026-09-28 00:00:00"],
            "source_system": ["app", "legacy_pos"],
            "status": ["DELIVERED", "DELIVERED"],
            "gmv": [100.0, 101.0],
            "discount": [0.0, 0.0],
            "delivery_fee": [10.0, 10.0],
            "promised_minutes": [10, 10],
            "delivered_minutes": [9, 9],
            "is_test": [False, False],
        })
        with self.assertRaises(ValueError):
            clean_orders(raw)


class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp_dir.name) / "outputs"
        cls.bundle = run_pipeline(ROOT / "data", cls.out, bootstrap_reps=50, seed=7, generate_reports=False)
        cls.metrics = cls.bundle.metrics

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def test_raw_row_accounting(self):
        self.assertEqual(self.metrics["raw_rows"], 340249)
        self.assertEqual(self.metrics["duplicate_order_rows_removed"], 3702)
        self.assertEqual(
            self.metrics["raw_rows"] - self.metrics["duplicate_order_rows_removed"],
            self.metrics["unique_rows_after_deduplication"],
        )

    def test_clean_delivered_count(self):
        self.assertEqual(self.metrics["delivered_orders_cleaned_all_weeks"], 316981)

    def test_night_and_day_partition(self):
        self.assertEqual(
            self.metrics["night_orders_since_launch"] + self.metrics["day_orders_since_launch"],
            self.metrics["since_launch_delivered_orders"],
        )

    def test_city_aliases_are_all_resolved(self):
        self.assertIn("BLR", self.bundle.data_quality["city_alias_spellings_standardized"])
        self.assertIn("Hyd", self.bundle.data_quality["city_alias_spellings_standardized"])
        self.assertEqual(len(self.bundle.city_net_gmv), 4)

    def test_refund_links_are_complete(self):
        self.assertEqual(self.bundle.data_quality["refund_original_ids_without_delivered_order"], 0)

    def test_dimension_integrity(self):
        self.assertEqual(self.bundle.data_quality["delivered_customer_dimension_misses"], 0)
        self.assertEqual(self.bundle.data_quality["delivered_store_dimension_misses"], 0)
        self.assertEqual(self.bundle.data_quality["delivered_rider_dimension_misses"], 0)
        self.assertEqual(self.bundle.data_quality["delivered_store_city_mismatches"], 0)

    def test_all_night_store_nights_are_costed(self):
        self.assertEqual(
            self.metrics["night_store_nights_including_zero_order"],
            self.metrics["night_store_count"] * self.metrics["night_counted_calendar_nights"],
        )
        self.assertEqual(self.metrics["night_counted_calendar_nights"], 57)

    def test_city_contribution_reconciles_to_total(self):
        city_total = self.bundle.city_night_contribution["contribution_total"].sum()
        expected = (
            self.metrics["night_contribution_per_order_inr"]
            * self.metrics["night_orders_since_launch"]
        )
        self.assertAlmostEqual(city_total, expected, places=6)

    def test_experiment_lift_and_interval(self):
        self.assertAlmostEqual(self.metrics["experiment_lift_pct"], 14.8549978, places=5)
        self.assertLess(
            self.metrics["experiment_lift_bootstrap_95ci_low_pct"],
            self.metrics["experiment_lift_pct"],
        )
        self.assertGreater(
            self.metrics["experiment_lift_bootstrap_95ci_high_pct"],
            self.metrics["experiment_lift_pct"],
        )

    def test_city_gmv_reconciles(self):
        city_total = self.bundle.city_net_gmv["net_gmv"].sum()
        self.assertAlmostEqual(
            city_total,
            self.bundle.launch_orders["net_gmv"].sum(),
            places=5,
        )

    def test_required_outputs_exist(self):
        for filename in [
            "answers.md", "answers_table.csv", "query_appendix.md", "business_takeaways.md",
            "metrics.json", "data_quality.json", "run_manifest.json",
            "city_net_gmv.csv", "city_night_contribution.csv",
            "experiment_summary.csv", "city_net_gmv.png",
            "night_contribution_by_city.png", "experiment_lift.png",
        ]:
            self.assertTrue((self.out / filename).is_file(), filename)


if __name__ == "__main__":
    unittest.main(verbosity=2)
