"""Unit tests for the E-Commerce Customer Churn & Retention pipeline."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from generate_data import generate_datasets
from etl_and_analysis import run_pipeline


class TestEcommercePipeline(unittest.TestCase):
    def test_end_to_end_pipeline(self) -> None:
        cust_path, ord_path = generate_datasets(seed=10, n_customers=300, n_orders=1200)
        self.assertTrue(cust_path.exists())
        self.assertTrue(ord_path.exists())

        summary = run_pipeline()
        self.assertEqual(summary["customers_clean"], 300)
        self.assertGreater(summary["delivered_orders"], 800)
        self.assertGreaterEqual(summary["churn_rate_pct"], 0.0)
        self.assertLessEqual(summary["churn_rate_pct"], 100.0)
        self.assertTrue(Path(summary["excel_path"]).exists())


if __name__ == "__main__":
    unittest.main()
