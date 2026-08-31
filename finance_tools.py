"""Financial tracking and reporting function tools for Google ADK Agents (Phase 7).

Provides tools for:
- log_expense
- log_income
- get_financial_summary
- get_spending_by_category
- list_transactions
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from pa_agent.db import SessionLocal, Transaction

logger = logging.getLogger("finance_tools")

CURRENCY_SYMBOLS = {
    "NGN": "₦",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "CAD": "CA$",
    "AUD": "AU$",
}


def normalize_currency(currency_input: str) -> str:
    """Normalizes currency symbols or codes to ISO 4217 uppercase code."""
    c = currency_input.strip()
    if c == "₦" or c.upper() in ["NGN", "NAIRA"]:
        return "NGN"
    if c == "$" or c.upper() in ["USD", "DOLLAR", "DOLLARS"]:
        return "USD"
    if c == "€" or c.upper() in ["EUR", "EURO", "EUROS"]:
        return "EUR"
    if c == "£" or c.upper() in ["GBP", "POUND", "POUNDS"]:
        return "GBP"
    return c.upper() if len(c) == 3 else "NGN"


def format_currency(amount: float, currency: str = "NGN") -> str:
    """Formats amount with currency symbol or code."""
    curr = normalize_currency(currency)
    symbol = CURRENCY_SYMBOLS.get(curr, f"{curr} ")
    return f"{symbol}{amount:,.2f}"


def infer_category(description: str, txn_type: str = "expense") -> str:
    """Infers category from description keywords if not explicitly provided."""
    desc_lower = description.lower()
    
    if txn_type == "income":
        if any(w in desc_lower for w in ["salary", "payroll", "wage"]):
            return "salary"
        if any(w in desc_lower for w in ["client", "freelance", "contract", "invoice", "project"]):
            return "freelance & clients"
        if any(w in desc_lower for w in ["dividend", "interest", "investment", "return", "crypto"]):
            return "investments"
        if any(w in desc_lower for w in ["gift", "bonus", "reward"]):
            return "bonus & gifts"
        return "income / other"

    # Expense heuristics
    if any(w in desc_lower for w in ["transport", "uber", "bolt", "taxi", "flight", "fuel", "gas", "bus", "train", "cab"]):
        return "transport"
    if any(w in desc_lower for w in ["food", "lunch", "dinner", "breakfast", "groceries", "supermarket", "restaurant", "coffee", "snack", "eat"]):
        return "food & dining"
    if any(w in desc_lower for w in ["electricity", "water", "internet", "wifi", "bill", "subscription", "netflix", "utility", "phone"]):
        return "utilities & bills"
    if any(w in desc_lower for w in ["rent", "housing", "lease", "mortgage", "maintenance"]):
        return "housing"
    if any(w in desc_lower for w in ["shopping", "clothes", "shoes", "gadget", "amazon", "electronics", "store"]):
        return "shopping"
    if any(w in desc_lower for w in ["health", "hospital", "medicine", "pharmacy", "doctor", "dental"]):
        return "healthcare"
    if any(w in desc_lower for w in ["entertainment", "movie", "game", "party", "concert"]):
        return "entertainment"
    
    return "general"


def log_expense(
    amount: float,
    description: str,
    category: Optional[str] = None,
    currency: str = "NGN",
    user_id: str = "default",
) -> Dict:
    """Logs an expense transaction with amount, description, category, and currency.

    Args:
        amount: Numeric expense value (e.g. 10000).
        description: Note describing the expense (e.g. 'Transport to client office').
        category: Optional category (e.g. 'transport', 'food & dining', 'utilities'). Auto-inferred if omitted.
        currency: Currency code or symbol (e.g. 'NGN', '₦', 'USD', '$').
        user_id: User identifier.
    """
    clean_curr = normalize_currency(currency)
    cat = (category.strip().lower() if category else infer_category(description, "expense"))
    
    session = SessionLocal()
    try:
        txn = Transaction(
            id=str(uuid.uuid4()),
            user_id=user_id,
            amount=abs(float(amount)),
            type="expense",
            category=cat,
            description=description.strip(),
            currency=clean_curr,
            date=datetime.now(timezone.utc),
        )
        session.add(txn)
        session.commit()
        logger.info(f"[EXPENSE LOGGED] id={txn.id} amount={txn.amount} {txn.currency} category={txn.category}")

        formatted = format_currency(txn.amount, txn.currency)
        return {
            "status": "success",
            "message": f"Recorded expense of {formatted} for '{txn.description}' [{txn.category}].",
            "transaction": {
                "id": txn.id,
                "type": txn.type,
                "amount": txn.amount,
                "currency": txn.currency,
                "formatted_amount": formatted,
                "category": txn.category,
                "description": txn.description,
                "date": txn.date.isoformat(),
            },
        }
    except Exception as e:
        session.rollback()
        logger.error(f"[LOG EXPENSE ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def log_income(
    amount: float,
    description: str,
    category: Optional[str] = None,
    currency: str = "NGN",
    user_id: str = "default",
) -> Dict:
    """Logs an income transaction with amount, description, source/category, and currency.

    Args:
        amount: Numeric income value (e.g. 150000).
        description: Note describing the income source (e.g. 'Payment from Client X').
        category: Optional category (e.g. 'freelance & clients', 'salary'). Auto-inferred if omitted.
        currency: Currency code or symbol (e.g. 'NGN', '₦', 'USD', '$').
        user_id: User identifier.
    """
    clean_curr = normalize_currency(currency)
    cat = (category.strip().lower() if category else infer_category(description, "income"))
    
    session = SessionLocal()
    try:
        txn = Transaction(
            id=str(uuid.uuid4()),
            user_id=user_id,
            amount=abs(float(amount)),
            type="income",
            category=cat,
            description=description.strip(),
            currency=clean_curr,
            date=datetime.now(timezone.utc),
        )
        session.add(txn)
        session.commit()
        logger.info(f"[INCOME LOGGED] id={txn.id} amount={txn.amount} {txn.currency} category={txn.category}")

        formatted = format_currency(txn.amount, txn.currency)
        return {
            "status": "success",
            "message": f"Recorded income of {formatted} from '{txn.description}' [{txn.category}].",
            "transaction": {
                "id": txn.id,
                "type": txn.type,
                "amount": txn.amount,
                "currency": txn.currency,
                "formatted_amount": formatted,
                "category": txn.category,
                "description": txn.description,
                "date": txn.date.isoformat(),
            },
        }
    except Exception as e:
        session.rollback()
        logger.error(f"[LOG INCOME ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def get_financial_summary(
    month: Optional[int] = None,
    year: Optional[int] = None,
    currency: str = "NGN",
    user_id: str = "default",
) -> Dict:
    """Calculates financial totals (total income, total expenses, net balance) for a specific month/year.

    Args:
        month: Target month (1-12, defaults to current month).
        year: Target year (e.g. 2026, defaults to current year).
        currency: Currency filter/display (default 'NGN').
        user_id: User identifier.
    """
    clean_curr = normalize_currency(currency)
    now = datetime.now(timezone.utc)
    target_month = month or now.month
    target_year = year or now.year

    session = SessionLocal()
    try:
        txns = (
            session.query(Transaction)
            .filter(
                Transaction.user_id == user_id,
                Transaction.currency == clean_curr,
            )
            .all()
        )

        month_txns = []
        for t in txns:
            t_date = t.date if t.date.tzinfo else t.date.replace(tzinfo=timezone.utc)
            if t_date.month == target_month and t_date.year == target_year:
                month_txns.append(t)

        total_income = sum(t.amount for t in month_txns if t.type == "income")
        total_expense = sum(t.amount for t in month_txns if t.type == "expense")
        net_balance = total_income - total_expense

        month_name = datetime(target_year, target_month, 1).strftime("%B %Y")
        logger.info(f"[FINANCIAL SUMMARY] {month_name}: Income={total_income} Expense={total_expense} Net={net_balance}")

        return {
            "status": "success",
            "period": month_name,
            "currency": clean_curr,
            "total_income": total_income,
            "formatted_income": format_currency(total_income, clean_curr),
            "total_expense": total_expense,
            "formatted_expense": format_currency(total_expense, clean_curr),
            "net_balance": net_balance,
            "formatted_net_balance": format_currency(net_balance, clean_curr),
            "transaction_count": len(month_txns),
        }
    except Exception as e:
        logger.error(f"[FINANCIAL SUMMARY ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def get_spending_by_category(
    month: Optional[int] = None,
    year: Optional[int] = None,
    currency: str = "NGN",
    user_id: str = "default",
) -> Dict:
    """Breaks down expenses by category for a specific month and year.

    Args:
        month: Target month (1-12, defaults to current month).
        year: Target year (defaults to current year).
        currency: Currency filter (default 'NGN').
        user_id: User identifier.
    """
    clean_curr = normalize_currency(currency)
    now = datetime.now(timezone.utc)
    target_month = month or now.month
    target_year = year or now.year

    session = SessionLocal()
    try:
        txns = (
            session.query(Transaction)
            .filter(
                Transaction.user_id == user_id,
                Transaction.currency == clean_curr,
                Transaction.type == "expense",
            )
            .all()
        )

        month_txns = []
        for t in txns:
            t_date = t.date if t.date.tzinfo else t.date.replace(tzinfo=timezone.utc)
            if t_date.month == target_month and t_date.year == target_year:
                month_txns.append(t)

        total_expense = sum(t.amount for t in month_txns)
        categories_dict: Dict[str, float] = {}
        for t in month_txns:
            categories_dict[t.category] = categories_dict.get(t.category, 0.0) + t.amount

        # Format sorted categories
        breakdown = []
        for cat, amt in sorted(categories_dict.items(), key=lambda x: x[1], reverse=True):
            pct = (amt / total_expense * 100) if total_expense > 0 else 0.0
            breakdown.append({
                "category": cat,
                "amount": amt,
                "formatted_amount": format_currency(amt, clean_curr),
                "percentage": round(pct, 1),
            })

        month_name = datetime(target_year, target_month, 1).strftime("%B %Y")
        return {
            "status": "success",
            "period": month_name,
            "currency": clean_curr,
            "total_expense": total_expense,
            "formatted_total_expense": format_currency(total_expense, clean_curr),
            "breakdown": breakdown,
        }
    except Exception as e:
        logger.error(f"[SPENDING BREAKDOWN ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def list_transactions(
    transaction_type: Optional[str] = None,
    limit: int = 20,
    user_id: str = "default",
) -> Dict:
    """Lists recent financial transactions.

    Args:
        transaction_type: Optional filter ('income' or 'expense').
        limit: Max transactions to return.
        user_id: User identifier.
    """
    session = SessionLocal()
    try:
        query = session.query(Transaction).filter(Transaction.user_id == user_id)
        if transaction_type:
            query = query.filter(Transaction.type == transaction_type.lower())
        
        txns = query.order_by(Transaction.date.desc()).limit(limit).all()
        formatted = []
        for t in txns:
            formatted.append({
                "id": t.id,
                "type": t.type,
                "amount": t.amount,
                "formatted_amount": format_currency(t.amount, t.currency),
                "currency": t.currency,
                "category": t.category,
                "description": t.description,
                "date": t.date.isoformat() if t.date else "",
            })

        return {
            "status": "success",
            "count": len(formatted),
            "transactions": formatted,
        }
    except Exception as e:
        logger.error(f"[LIST TRANSACTIONS ERROR]: {e}")
        return {"status": "error", "message": str(e), "transactions": []}
    finally:
        session.close()
