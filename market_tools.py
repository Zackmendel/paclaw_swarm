"""Stock and Cryptocurrency research, analysis, and watchlist tools (Phase 9).

Provides tools for:
- analyze_asset
- compare_assets
- manage_watchlist
- get_watchlist_performance
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

import yfinance as yf

from pa_agent.db import SessionLocal, WatchlistItem

logger = logging.getLogger("market_tools")

DEFAULT_WATCHLIST = ["NVDA", "AAPL", "MSFT", "BTC-USD", "ETH-USD"]
CRYPTO_MAPPING = {
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "SOL": "SOL-USD",
    "DOGE": "DOGE-USD",
    "XRP": "XRP-USD",
    "ADA": "ADA-USD",
    "BNB": "BNB-USD",
}


def normalize_symbol(symbol: str) -> str:
    """Normalizes ticker symbol, handles crypto shortcuts ($BTC -> BTC-USD)."""
    s = symbol.strip().upper().replace("$", "")
    return CRYPTO_MAPPING.get(s, s)


def format_large_number(num: Optional[float]) -> str:
    """Formats large financial numbers with B/M/T suffixes."""
    if num is None:
        return "N/A"
    if num >= 1e12:
        return f"${num / 1e12:.2f}T"
    if num >= 1e9:
        return f"${num / 1e9:.2f}B"
    if num >= 1e6:
        return f"${num / 1e6:.2f}M"
    return f"${num:,.2f}"


def analyze_asset(symbol: str, period: str = "1mo") -> Dict:
    """Performs quantitative and fundamental analysis of a stock, ETF, or cryptocurrency.

    Args:
        symbol: Ticker symbol (e.g. 'NVDA', 'AAPL', 'BTC-USD', 'ETH-USD').
        period: Analysis timeframe ('5d', '1mo', '3mo', '6mo', '1y', 'ytd', default '1mo').
    """
    clean_sym = normalize_symbol(symbol)
    logger.info(f"[ANALYZE ASSET] Symbol: {clean_sym} Period: {period}")

    try:
        ticker = yf.Ticker(clean_sym)
        # Fast info & history
        fast_info = getattr(ticker, "fast_info", None)
        hist = ticker.history(period=period)

        if hist.empty:
            return {
                "status": "error",
                "message": f"No historical market data found for symbol '{clean_sym}'.",
                "symbol": clean_sym,
            }

        start_price = float(hist["Close"].iloc[0])
        current_price = float(hist["Close"].iloc[-1])
        period_high = float(hist["High"].max())
        period_low = float(hist["Low"].min())
        pct_change = ((current_price - start_price) / start_price) * 100

        # Fundamental data from info if available
        info = {}
        try:
            info = ticker.info or {}
        except Exception:
            pass

        market_cap = getattr(fast_info, "market_cap", info.get("marketCap"))
        pe_ratio = info.get("trailingPE") or info.get("forwardPE")
        fifty_two_high = getattr(fast_info, "year_high", info.get("fiftyTwoWeekHigh"))
        fifty_two_low = getattr(fast_info, "year_low", info.get("fiftyTwoWeekLow"))
        short_name = info.get("shortName") or info.get("longName") or clean_sym

        summary_text = (
            f"📊 <b>{short_name} ({clean_sym})</b>\n"
            f"• <b>Current Price:</b> ${current_price:,.2f}\n"
            f"• <b>{period.upper()} Return:</b> {pct_change:+.2f}%\n"
            f"• <b>{period.upper()} Range:</b> ${period_low:,.2f} – ${period_high:,.2f}\n"
            f"• <b>52-Week Range:</b> ${fifty_two_low or 0:,.2f} – ${fifty_two_high or 0:,.2f}\n"
            f"• <b>Market Cap:</b> {format_large_number(market_cap)}\n"
            + (f"• <b>P/E Ratio:</b> {pe_ratio:.2f}\n" if pe_ratio else "")
        )

        return {
            "status": "success",
            "symbol": clean_sym,
            "name": short_name,
            "current_price": current_price,
            "period": period,
            "period_return_pct": round(pct_change, 2),
            "period_high": period_high,
            "period_low": period_low,
            "market_cap": market_cap,
            "formatted_market_cap": format_large_number(market_cap),
            "pe_ratio": round(pe_ratio, 2) if pe_ratio else None,
            "52_week_high": fifty_two_high,
            "52_week_low": fifty_two_low,
            "summary": summary_text,
        }
    except Exception as e:
        logger.error(f"[ANALYZE ASSET ERROR]: {e}")
        return {"status": "error", "message": str(e), "symbol": clean_sym}


def compare_assets(symbols: List[str], period: str = "1mo") -> Dict:
    """Compares multiple stocks, ETFs, or cryptocurrencies side-by-side.

    Args:
        symbols: List of ticker symbols (e.g. ['NVDA', 'AMD'] or ['BTC-USD', 'ETH-USD']).
        period: Timeframe for comparative return ('5d', '1mo', '3mo', '1y', default '1mo').
    """
    clean_symbols = [normalize_symbol(s) for s in symbols]
    logger.info(f"[COMPARE ASSETS] Symbols: {clean_symbols} Period: {period}")

    analyses = []
    for s in clean_symbols:
        res = analyze_asset(s, period=period)
        if res.get("status") == "success":
            analyses.append(res)

    if not analyses:
        return {
            "status": "error",
            "message": f"Could not retrieve comparative data for symbols: {clean_symbols}",
        }

    # Sort by period return descending
    sorted_analyses = sorted(analyses, key=lambda x: x.get("period_return_pct", 0), reverse=True)
    top_performer = sorted_analyses[0]

    lines = [f"📈 <b>Asset Comparison ({period.upper()})</b>\n"]
    for a in sorted_analyses:
        ret = a["period_return_pct"]
        sign = "+" if ret >= 0 else ""
        lines.append(
            f"• <b>{a['symbol']}</b>: ${a['current_price']:,.2f} ({sign}{ret:.2f}%) | Mkt Cap: {a['formatted_market_cap']}"
        )
    lines.append(f"\n🏆 <b>Top Outperformer:</b> {top_performer['symbol']} ({top_performer['period_return_pct']:+.2f}%)")

    return {
        "status": "success",
        "period": period,
        "comparison_count": len(analyses),
        "top_performer": top_performer["symbol"],
        "top_return_pct": top_performer["period_return_pct"],
        "assets": sorted_analyses,
        "formatted_report": "\n".join(lines),
    }


def manage_watchlist(
    action: str,
    symbol: Optional[str] = None,
    user_id: str = "default",
) -> Dict:
    """Manages the user's tracked stock and crypto watchlist (add, remove, list).

    Args:
        action: 'add', 'remove', or 'list'.
        symbol: Ticker symbol (required for 'add' / 'remove').
        user_id: User identifier.
    """
    act = action.strip().lower()
    session = SessionLocal()
    try:
        if act == "add":
            if not symbol:
                return {"status": "error", "message": "Symbol is required to add to watchlist."}
            clean_sym = normalize_symbol(symbol)
            asset_type = "crypto" if "-USD" in clean_sym else "stock"

            existing = (
                session.query(WatchlistItem)
                .filter(WatchlistItem.user_id == user_id, WatchlistItem.symbol == clean_sym)
                .first()
            )
            if not existing:
                item = WatchlistItem(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    symbol=clean_sym,
                    asset_type=asset_type,
                )
                session.add(item)
                session.commit()
            return {"status": "success", "message": f"Added {clean_sym} to your watchlist."}

        elif act == "remove":
            if not symbol:
                return {"status": "error", "message": "Symbol is required to remove from watchlist."}
            clean_sym = normalize_symbol(symbol)
            item = (
                session.query(WatchlistItem)
                .filter(WatchlistItem.user_id == user_id, WatchlistItem.symbol == clean_sym)
                .first()
            )
            if item:
                session.delete(item)
                session.commit()
                return {"status": "success", "message": f"Removed {clean_sym} from your watchlist."}
            return {"status": "error", "message": f"Symbol {clean_sym} was not in your watchlist."}

        else:  # list
            items = session.query(WatchlistItem).filter(WatchlistItem.user_id == user_id).all()
            symbols = [i.symbol for i in items] or DEFAULT_WATCHLIST
            return {
                "status": "success",
                "symbols": symbols,
                "count": len(symbols),
            }
    except Exception as e:
        session.rollback()
        logger.error(f"[MANAGE WATCHLIST ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def get_watchlist_performance(period: str = "5d", user_id: str = "default") -> Dict:
    """Evaluates periodic performance across all tracked assets in the user's watchlist.

    Args:
        period: Performance timeframe ('5d', '1mo', '3mo', '1y', default '5d' for weekly).
        user_id: User identifier.
    """
    watchlist_res = manage_watchlist(action="list", user_id=user_id)
    symbols = watchlist_res.get("symbols", DEFAULT_WATCHLIST)

    results = []
    for s in symbols:
        analysis = analyze_asset(s, period=period)
        if analysis.get("status") == "success":
            results.append(analysis)

    if not results:
        return {
            "status": "error",
            "message": "Could not calculate watchlist performance.",
            "watchlist": symbols,
        }

    # Sort gainers to losers
    sorted_results = sorted(results, key=lambda x: x.get("period_return_pct", 0), reverse=True)

    lines = [f"📊 <b>Watchlist Performance ({period.upper()})</b>\n"]
    for r in sorted_results:
        ret = r["period_return_pct"]
        badge = "🟢" if ret >= 0 else "🔴"
        sign = "+" if ret >= 0 else ""
        lines.append(f"{badge} <b>{r['symbol']}</b>: ${r['current_price']:,.2f} ({sign}{ret:.2f}%)")

    return {
        "status": "success",
        "period": period,
        "watchlist_count": len(results),
        "assets": sorted_results,
        "report": "\n".join(lines),
    }
