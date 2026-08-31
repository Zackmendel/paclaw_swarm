"""Unit and Integration tests for Phase 11 Business + Data Analysis Agent & Tools."""

import os
import unittest

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.analytics_agent import analytics_agent
from pa_agent.analytics_tools import (
    analyze_business_dataset,
    list_business_reports,
    load_and_inspect_csv,
    run_safe_data_query,
    save_business_report,
)
from pa_agent.db import Base, BusinessReport, DatasetRecord, SessionLocal, engine


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


SAMPLE_SALES_CSV = """product,category,sales,quantity
Widget A,Hardware,100.0,2
Widget A,Hardware,200.0,4
Widget B,Software,300.0,1
Widget B,Software,500.0,2
Widget C,Accessories,50.0,5
Widget C,Accessories,70.0,7
"""


class TestPhase11BusinessAnalytics(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_agent_initialization_and_registration(self):
        self.assertEqual(analytics_agent.name, "analytics_agent")
        self.assertEqual(len(analytics_agent.tools), 5)

        sub_agent_names = [sa.name for sa in orchestrator_agent.sub_agents]
        self.assertIn("analytics_agent", sub_agent_names)

    def test_load_and_inspect_csv(self):
        res = load_and_inspect_csv(
            file_path_or_csv_text=SAMPLE_SALES_CSV,
            dataset_name="sales_q3",
            user_id="biz_user_1",
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["dataset_name"], "sales_q3")
        self.assertEqual(res["row_count"], 6)
        self.assertIn("product", res["columns"])
        self.assertIn("sales", res["columns"])
        self.assertEqual(len(res["preview"]), 3)

        # Check DB
        session = SessionLocal()
        record = session.query(DatasetRecord).filter(DatasetRecord.name == "sales_q3").first()
        self.assertIsNotNone(record)
        self.assertEqual(record.row_count, 6)
        session.close()

    def test_highest_average_sales_product_calculation(self):
        # 1. Load CSV
        load_and_inspect_csv(SAMPLE_SALES_CSV, dataset_name="sales_dataset")

        # 2. Query highest average sales by product
        res = analyze_business_dataset(
            dataset_name_or_path="sales_dataset",
            metric_column="sales",
            group_by_column="product",
            aggregation="mean",
        )
        self.assertEqual(res["status"], "success")
        # Widget B has sales 300 & 500 -> average 400.0
        self.assertEqual(res["top_ranked"]["group"], "Widget B")
        self.assertEqual(res["top_ranked"]["value"], 400.0)

        # Widget C has sales 50 & 70 -> average 60.0
        self.assertEqual(res["lowest_ranked"]["group"], "Widget C")
        self.assertEqual(res["lowest_ranked"]["value"], 60.0)
        self.assertIn("Widget B", res["summary"])

    def test_overall_metrics_aggregation(self):
        load_and_inspect_csv(SAMPLE_SALES_CSV, dataset_name="sales_dataset")

        res = analyze_business_dataset(
            dataset_name_or_path="sales_dataset",
            metric_column="sales",
            aggregation="sum",
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["total"], 1220.0)  # 100+200+300+500+50+70
        self.assertAlmostEqual(res["mean"], 1220.0 / 6, places=2)
        self.assertEqual(res["max"], 500.0)
        self.assertEqual(res["min"], 50.0)

    def test_safe_data_query(self):
        load_and_inspect_csv(SAMPLE_SALES_CSV, dataset_name="sales_dataset")

        res = run_safe_data_query(
            query_expression="sales > 250",
            dataset_name_or_path="sales_dataset",
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["matching_rows"], 2)  # Widget B: 300 and 500
        self.assertEqual(res["total_rows"], 6)

    def test_business_report_persistence(self):
        res_save = save_business_report(
            title="Q3 Product Sales Analysis",
            query="Which product has highest average sales?",
            summary="Widget B is the top revenue generator with $400.00 average sales.",
            metrics={"top_product": "Widget B", "avg_sales": 400.0, "total_revenue": 1220.0},
            user_id="biz_user_1",
        )
        self.assertEqual(res_save["status"], "success")

        # Query DB
        res_list = list_business_reports(user_id="biz_user_1")
        self.assertEqual(res_list["status"], "success")
        self.assertEqual(res_list["count"], 1)
        self.assertEqual(res_list["reports"][0]["title"], "Q3 Product Sales Analysis")
        self.assertEqual(res_list["reports"][0]["metrics"]["avg_sales"], 400.0)


if __name__ == "__main__":
    unittest.main()
