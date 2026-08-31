"""Unit and Integration tests for Phase 7 Finance Agent & Tools."""

import os
import unittest
from datetime import datetime, timezone

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.db import Base, SessionLocal, Transaction, engine
from pa_agent.finance_agent import finance_agent
from pa_agent.finance_tools import (
    format_currency,
    get_financial_summary,
    get_spending_by_category,
    infer_category,
    list_transactions,
    log_expense,
    log_income,
    normalize_currency,
)


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase7FinanceAgent(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_finance_agent_initialization(self):
        self.assertEqual(finance_agent.name, "finance_agent")
        self.assertEqual(len(finance_agent.tools), 5)
        tool_names = [t.__name__ for t in finance_agent.tools]
        self.assertIn("log_expense", tool_names)
        self.assertIn("log_income", tool_names)
        self.assertIn("get_financial_summary", tool_names)
        self.assertIn("get_spending_by_category", tool_names)
        self.assertIn("list_transactions", tool_names)

    def test_currency_normalization_and_formatting(self):
        self.assertEqual(normalize_currency("₦"), "NGN")
        self.assertEqual(normalize_currency("$"), "USD")
        self.assertEqual(normalize_currency("€"), "EUR")
        self.assertEqual(normalize_currency("£"), "GBP")

        self.assertEqual(format_currency(10000, "NGN"), "₦10,000.00")
        self.assertEqual(format_currency(150, "USD"), "$150.00")
        self.assertEqual(format_currency(50.5, "EUR"), "€50.50")
        self.assertEqual(format_currency(2000, "GBP"), "£2,000.00")

    def test_category_inference(self):
        self.assertEqual(infer_category("Uber ride to airport", "expense"), "transport")
        self.assertEqual(infer_category("Supermarket groceries", "expense"), "food & dining")
        self.assertEqual(infer_category("Monthly Netflix subscription", "expense"), "utilities & bills")
        self.assertEqual(infer_category("Payment from Client X", "income"), "freelance & clients")
        self.assertEqual(infer_category("Monthly tech salary", "income"), "salary")

    def test_log_expense_persistence(self):
        res = log_expense(amount=10000, description="Transport to client office", currency="₦")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["transaction"]["amount"], 10000.0)
        self.assertEqual(res["transaction"]["currency"], "NGN")
        self.assertEqual(res["transaction"]["category"], "transport")
        self.assertEqual(res["transaction"]["formatted_amount"], "₦10,000.00")

        # Verify DB
        session = SessionLocal()
        txn = session.query(Transaction).filter(Transaction.id == res["transaction"]["id"]).first()
        self.assertIsNotNone(txn)
        self.assertEqual(txn.type, "expense")
        self.assertEqual(txn.amount, 10000.0)
        session.close()

    def test_log_income_persistence(self):
        res = log_income(amount=150000, description="Payment from Client X", currency="NGN")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["transaction"]["amount"], 150000.0)
        self.assertEqual(res["transaction"]["type"], "income")
        self.assertEqual(res["transaction"]["category"], "freelance & clients")
        self.assertEqual(res["transaction"]["formatted_amount"], "₦150,000.00")

        # Verify DB
        session = SessionLocal()
        txn = session.query(Transaction).filter(Transaction.id == res["transaction"]["id"]).first()
        self.assertIsNotNone(txn)
        self.assertEqual(txn.type, "income")
        self.assertEqual(txn.amount, 150000.0)
        session.close()

    def test_financial_summary_aggregation(self):
        # 1. Log Income & Expenses
        log_income(amount=150000, description="Client retainer", currency="NGN")
        log_expense(amount=10000, description="Uber transport", currency="NGN")
        log_expense(amount=5000, description="Lunch at restaurant", currency="NGN")

        now = datetime.now(timezone.utc)
        summary = get_financial_summary(month=now.month, year=now.year, currency="NGN")
        self.assertEqual(summary["status"], "success")
        self.assertEqual(summary["total_income"], 150000.0)
        self.assertEqual(summary["total_expense"], 15000.0)
        self.assertEqual(summary["net_balance"], 135000.0)
        self.assertEqual(summary["formatted_net_balance"], "₦135,000.00")
        self.assertEqual(summary["transaction_count"], 3)

    def test_spending_by_category_breakdown(self):
        log_expense(amount=10000, description="Flight ticket", category="transport", currency="NGN")
        log_expense(amount=5000, description="Dinner with friend", category="food & dining", currency="NGN")

        now = datetime.now(timezone.utc)
        cat_report = get_spending_by_category(month=now.month, year=now.year, currency="NGN")
        self.assertEqual(cat_report["status"], "success")
        self.assertEqual(cat_report["total_expense"], 15000.0)
        
        breakdown = cat_report["breakdown"]
        self.assertEqual(len(breakdown), 2)
        # Top category should be transport (10000/15000 = 66.7%)
        self.assertEqual(breakdown[0]["category"], "transport")
        self.assertEqual(breakdown[0]["amount"], 10000.0)
        self.assertEqual(breakdown[0]["percentage"], 66.7)
        # Second category is food & dining (5000/15000 = 33.3%)
        self.assertEqual(breakdown[1]["category"], "food & dining")
        self.assertEqual(breakdown[1]["amount"], 5000.0)
        self.assertEqual(breakdown[1]["percentage"], 33.3)

    def test_list_transactions_filtering(self):
        log_income(amount=50000, description="Freelance work", currency="NGN")
        log_expense(amount=2000, description="Coffee", currency="NGN")

        # All
        all_txns = list_transactions()
        self.assertEqual(all_txns["count"], 2)

        # Only expenses
        expense_txns = list_transactions(transaction_type="expense")
        self.assertEqual(expense_txns["count"], 1)
        self.assertEqual(expense_txns["transactions"][0]["description"], "Coffee")

        # Only income
        income_txns = list_transactions(transaction_type="income")
        self.assertEqual(income_txns["count"], 1)
        self.assertEqual(income_txns["transactions"][0]["description"], "Freelance work")


if __name__ == "__main__":
    unittest.main()
