"""Domain model and input parsing. Money is stored as integer cents - never floats."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_AMOUNT = Decimal("10000000")


@dataclass(frozen=True)
class Expense:
    spent_on: date
    amount_cents: int
    category: str
    note: str = ""
    id: int | None = None


def parse_amount(text) -> int:
    """'1,234.5' -> 123450 cents. Rejects non-numbers, zero, negatives and absurd values."""
    try:
        d = Decimal(str(text).replace(",", "").strip())
    except InvalidOperation:
        raise ValueError(f"invalid amount: {text!r}") from None
    if not d.is_finite() or d <= 0:
        raise ValueError("amount must be a positive number")
    if d > MAX_AMOUNT:
        raise ValueError("amount is too large")
    return int((d * 100).to_integral_value(ROUND_HALF_UP))


def fmt_money(cents: int) -> str:
    return f"{cents // 100:,}.{cents % 100:02d}"


def normalize_category(text: str) -> str:
    c = " ".join(str(text).lower().split())
    if not c:
        raise ValueError("category cannot be empty")
    return c


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        raise ValueError(f"invalid date {text!r} (use YYYY-MM-DD)") from None


def month_bounds(month: str) -> tuple[date, date]:
    """'2026-11' -> (2026-11-01, 2026-12-01) as a half-open range."""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month or ""):
        raise ValueError(f"invalid month {month!r} (use YYYY-MM)")
    y, m = int(month[:4]), int(month[5:])
    return date(y, m, 1), date(y + (m == 12), m % 12 + 1, 1)
