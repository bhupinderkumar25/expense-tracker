"""Plain-text rendering (ASCII only, so it prints correctly in any Windows console)."""
from __future__ import annotations

from datetime import date, timedelta

from .db import Repository
from .models import Expense, fmt_money, month_bounds


def table(headers: list[str], rows: list[list[str]], right: set[int] = frozenset()) -> str:
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *rows)] if rows else [len(h) for h in headers]
    def line(cells):
        return "  ".join(str(c).rjust(w) if i in right else str(c).ljust(w) for i, (c, w) in enumerate(zip(cells, widths))).rstrip()
    return "\n".join([line(headers), "  ".join("-" * w for w in widths), *[line(r) for r in rows]])


def bar(value: int, maximum: int, width: int = 20) -> str:
    return "#" * round(width * value / maximum) if maximum else ""


def expense_table(expenses: list[Expense]) -> str:
    if not expenses:
        return "No expenses found."
    rows = [[e.id, e.spent_on.isoformat(), fmt_money(e.amount_cents), e.category, e.note] for e in expenses]
    return table(["ID", "Date", "Amount", "Category", "Note"], rows, right={0, 2}) + \
        f"\n\n{len(expenses)} expense(s), total {fmt_money(sum(e.amount_cents for e in expenses))}"


def summary(repo: Repository, month: str, today: date) -> str:
    start, end = month_bounds(month)
    prev_start = (start - timedelta(days=1)).replace(day=1)
    total, prev_total = repo.total(start, end), repo.total(prev_start, start)
    cats, budgets = repo.category_totals(start, end), repo.budgets()
    days_in_month = (end - start).days
    elapsed = today.day if start <= today < end else days_in_month

    out = [f"Summary for {start:%B %Y}", ""]
    if not cats and not budgets:
        return "\n".join(out + ["No expenses recorded for this month."])
    names = list(cats) + [c for c in budgets if c not in cats]
    biggest = max(cats.values(), default=0)
    rows = []
    for c in names:
        spent, b = cats.get(c, 0), budgets.get(c)
        used = "-" if not b else f"{spent * 100 // b}%" + (" OVER" if spent > b else "")
        pct = f"{spent * 100 / total:.0f}%" if total else "0%"
        rows.append([c, fmt_money(spent), pct, fmt_money(b) if b else "-", used, bar(spent, biggest)])
    out.append(table(["Category", "Spent", "Share", "Budget", "Used", ""], rows, right={1, 2, 3, 4}))
    out += ["", f"Total spent      : {fmt_money(total)}", f"Daily average    : {fmt_money(total // elapsed)}"]
    if start <= today < end:
        out.append(f"Projected month  : {fmt_money(total * days_in_month // elapsed)}  (at current pace)")
    if prev_total:
        out.append(f"vs previous month: {(total - prev_total) * 100 / prev_total:+.1f}%  (prev {fmt_money(prev_total)})")
    return "\n".join(out)


def trend(repo: Repository, n: int) -> str:
    data = repo.monthly_totals(n)
    if not data:
        return "No expenses recorded yet."
    biggest = max(c for _, c in data)
    return table(["Month", "Total", ""], [[m, fmt_money(c), bar(c, biggest, 30)] for m, c in data], right={1})
