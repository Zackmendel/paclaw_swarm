"""Unit and Integration tests for Phase 9 Stock/Crypto Research Agent & Tools."""

import os
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd

# Force SQLite for tests
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("SQLITE_DB_PATH", ":memory:")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

from pa_agent.agent import agent as orchestrator_agent
from pa_agent.db import Base, SessionLocal, WatchlistItem, engine
from pa_agent.market_agent import market_agent
from pa_agent.market_tools import (
    analyze_asset,
    compare_assets,
    format_large_number,
    get_watchlist_performance,
    manage_watchlist,
    normalize_symbol,
)


def _reset_db():
    """Recreates database tables for testing."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


class TestPhase9MarketResearch(unittest.TestCase):

    def setUp(self):
        _reset_db()

    def test_market_agent_initialization_and_registration(self):
        self.assertEqual(market_agent.name, "market_agent")
        self.assertEqual(len(market_agent.tools), 4)

        sub_agent_names = [sa.name for sa in orchestrator_agent.sub_agents]
        self.assertIn("market_agent", sub_agent_names)

    def test_symbol_normalization_and_formatting(self):
        self.assertEqual(normalize_symbol("$NVDA"), "NVDA")
        self.assertEqual(normalize_symbol("btc"), "BTC-USD")
        self.assertEqual(normalize_symbol("eth"), "ETH-USD")
        self.assertEqual(normalize_symbol("AAPL"), "AAPL")

        self.assertEqual(format_large_number(3.2e12), "$3.20T")
        self.assertEqual(format_large_number(550e9), "$550.00B")
        self.assertEqual(format_large_number(45e6), "$45.00M")

    @patch("pa_agent.market_tools.yf.Ticker")
    def test_analyze_asset_mocked(self, mock_ticker_cls):
        mock_ticker = MagicMock()
        mock_ticker_cls.return_value = mock_ticker

        # Mock history dataframe
        mock_df = pd.DataFrame(
            {
                "Close": [100.0, 110.0, 125.0],
                "High": [105.0, 115.0, 130.0],
                "Low": [95.0, 105.0, 120.0],
                "Volume": [1000000, 1200000, 1500000],
            }
        )
        mock_ticker.history.return_value = mock_df

        # Mock info & fast_info
        mock_fast_info = MagicMock()
        mock_fast_info.market_cap = 3000000000000
        mock_fast_info.year_high = 140.0
        mock_fast_info.year_low = 80.0
        mock_ticker.fast_info = mock_fast_info
        mock_ticker.info = {
            "shortName": "NVIDIA Corporation",
            "trailingPE": 45.5,
        }

        res = analyze_asset("NVDA", period="1mo")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["symbol"], "NVDA")
        self.assertEqual(res["current_price"], 125.0)
        self.assertEqual(res["period_return_pct"], 25.0)  # (125-100)/100 = +25%
        self.assertEqual(res["period_high"], 130.0)
        self.assertEqual(res["pe_ratio"], 45.5)
        self.assertIn("NVIDIA Corporation", res["summary"])

    @patch("pa_agent.market_tools.analyze_asset")
    def test_compare_assets_mocked(self, mock_analyze):
        mock_analyze.side_effect = lambda sym, period="1mo": {
            "status": "success",
            "symbol": sym,
            "current_price": 120.0 if sym == "NVDA" else 150.0,
            "period_return_pct": 18.5 if sym == "NVDA" else 6.2,
            "formatted_market_cap": "$3.00T" if sym == "NVDA" else "$240.00B",
        }

        res = compare_assets(["NVDA", "AMD"], period="1mo")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["comparison_count"], 2)
        self.assertEqual(res["top_performer"], "NVDA")
        self.assertEqual(res["top_return_pct"], 18.5)
        self.assertIn("Top Outperformer:</b> NVDA", res["formatted_report"])

    def test_manage_watchlist_persistence(self):
        # 1. Initial list
        res_list = manage_watchlist(action="list", user_id="trader_1")
        self.assertEqual(res_list["status"], "success")

        # 2. Add Stock
        res_add = manage_watchlist(action="add", symbol="TSLA", user_id="trader_1")
        self.assertEqual(res_add["status"], "success")

        # 3. Add Crypto
        res_add_crypto = manage_watchlist(action="add", symbol="SOL", user_id="trader_1")
        self.assertEqual(res_add_crypto["status"], "success")

        # 4. Verify in DB
        res_list2 = manage_watchlist(action="list", user_id="trader_1")
        self.assertIn("TSLA", res_list2["symbols"])
        self.assertIn("SOL-USD", res_list2["symbols"])

        # 5. Remove Stock
        res_remove = manage_watchlist(action="remove", symbol="TSLA", user_id="trader_1")
        self.assertEqual(res_remove["status"], "success")

        res_list3 = manage_watchlist(action="list", user_id="trader_1")
        self.assertNotIn("TSLA", res_list3["symbols"])
        self.assertIn("SOL-USD", res_list3["symbols"])

    @patch("pa_agent.market_tools.manage_watchlist")
    @patch("pa_agent.market_tools.analyze_asset")
    def test_get_watchlist_performance_mocked(self, mock_analyze, mock_watchlist):
        mock_watchlist.return_value = {"status": "success", "symbols": ["NVDA", "BTC-USD"]}
        mock_analyze.side_effect = lambda sym, period="5d": {
            "status": "success",
            "symbol": sym,
            "current_price": 125.0 if sym == "NVDA" else 62000.0,
            "period_return_pct": 5.4 if sym == "NVDA" else -2.1,
        }

        res = get_watchlist_performance(period="5d", user_id="trader_1")
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["watchlist_count"], 2)
        # Top gainer should be NVDA
        self.assertEqual(res["assets"][0]["symbol"], "NVDA")
        self.assertIn("🟢 <b>NVDA</b>", res["report"])
        self.assertIn("🔴 <b>BTC-USD</b>", res["report"])


if __name__ == "__main__":
    unittest.main()
