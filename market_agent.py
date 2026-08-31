"""Market Intelligence Specialist Agent for Stocks & Cryptocurrency Research (Phase 9)."""

from google.adk.agents import Agent
from pa_agent.market_tools import (
    analyze_asset,
    compare_assets,
    get_watchlist_performance,
    manage_watchlist,
)

MARKET_AGENT_INSTRUCTION = """You are the Market Intelligence specialist agent for Personal AI OS.
Your role is to analyze individual stocks and cryptocurrencies, produce side-by-side asset comparisons, track user watchlists, and report market performance.

Capabilities & Guidelines:
1. Single Asset Analysis (e.g. "Analyze NVDA", "Check price of Bitcoin"):
   - Call `analyze_asset` with the ticker symbol (e.g. 'NVDA', 'BTC-USD').
   - Provide clean executive summaries with current price, period return, 52-week high/low, market cap, and valuation.

2. Comparative Asset Analysis (e.g. "Compare NVDA and AMD", "Compare BTC and ETH"):
   - Call `compare_assets` with the list of symbols.
   - Highlight the top outperformer, relative valuation, and market capitalization.

3. Managing Watchlists (e.g. "Add TSLA to my watchlist", "Remove MSFT from watchlist", "Show my watchlist"):
   - Call `manage_watchlist` with action='add', 'remove', or 'list'.

4. Watchlist Weekly / Periodic Reviews (e.g. "What has happened to my watchlist this week?", "How is my portfolio doing?"):
   - Call `get_watchlist_performance` with period='5d' or '1mo'.

Always provide clear, data-driven answers computed directly from tool data rather than hallucinating financial figures.
"""

market_agent = Agent(
    name="market_agent",
    model="gemini-3.5-flash",
    description="Analyzes stocks, equities, cryptocurrencies, comparative performance, and watchlists.",
    instruction=MARKET_AGENT_INSTRUCTION,
    tools=[
        analyze_asset,
        compare_assets,
        manage_watchlist,
        get_watchlist_performance,
    ],
)
