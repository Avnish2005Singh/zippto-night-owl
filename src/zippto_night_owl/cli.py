from __future__ import annotations
import argparse
import logging
from pathlib import Path
from .pipeline import run_pipeline

def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Zippto Night Owl analysis.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--bootstrap-reps", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=20261224)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    bundle = run_pipeline(args.data_dir, args.output_dir, args.bootstrap_reps, args.seed)
    print(f"Analysis complete. {bundle.metrics['delivered_orders_cleaned_all_weeks']:,} cleaned delivered orders.")
    print(f"Night contribution/order: ₹{bundle.metrics['night_contribution_per_order_inr']:.2f}")
    print(f"Experiment lift: +{bundle.metrics['experiment_lift_pct']:.2f}%")
    print(f"Outputs: {args.output_dir.resolve()}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
