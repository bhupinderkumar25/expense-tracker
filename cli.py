"""Command-line interface."""
from __future__ import annotations

import argparse
import csv
import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from . import report
from .db import Repository
from .models import Expense, fmt_money, normalize_category, parse_amount, parse_date

DEFAULT_DB = os.environ.get("EXPENSE_DB", str(Path.home() / ".expense_tracker.db"))
CSV_FIELDS = ["date", "amount", "category", "note"]


def cmd_add(a, repo, today):
    when = parse_date(a.date) if a.date else today
    e = Expense(when, parse_amount(a.amount), normalize_category(a.category), " ".join(a.note))
    print(f"Added #{repo.add(e)}: {fmt_money(e.amount_cents)} {e.category} on {when}")


def cmd_list(a, repo, today):
    start, end = (None, None)
    if a.month:
        from .models import month_bounds
        start, end = month_bounds(a.month)
    cat = normalize_category(a.category) if a.category else None
    print(report.expense_table(repo.list(start, end, cat, a.limit)))


def cmd_delete(a, repo, today):
    if not repo.delete(a.id):
        raise ValueError(f"no expense with id {a.id}")
    print(f"Deleted #{a.id}")


def cmd_summary(a, repo, today):
    print(report.summary(repo, a.month or f"{today:%Y-%m}", today))


def cmd_trend(a, repo, today):
    print(report.trend(repo, a.months))


def cmd_budget(a, repo, today):
    if a.category is None:
        b = repo.budgets()
        print("\n".join(f"{c}: {fmt_money(v)} / month" for c, v in b.items()) or "No budgets set. Example: budget food 6000")
        return
    if a.amount is None:
        raise ValueError("give an amount, e.g.  budget food 6000")
    cat = normalize_category(a.category)
    repo.set_budget(cat, parse_amount(a.amount))
    print(f"Budget for {cat}: {fmt_money(parse_amount(a.amount))} / month")


def cmd_export(a, repo, today):
    rows = repo.list()
    with open(a.file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_FIELDS)
        for e in reversed(rows):
            w.writerow([e.spent_on.isoformat(), f"{e.amount_cents // 100}.{e.amount_cents % 100:02d}", e.category, e.note])
    print(f"Exported {len(rows)} expense(s) to {a.file}")


def cmd_import(a, repo, today):
    good, problems = [], []
    with open(a.file, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = {"date", "amount", "category"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV is missing column(s): {', '.join(sorted(missing))}")
        for n, row in enumerate(reader, start=2):
            try:
                good.append(Expense(parse_date(row["date"]), parse_amount(row["amount"]),
                                    normalize_category(row["category"]), (row.get("note") or "").strip()))
            except ValueError as e:
                problems.append(f"  line {n}: {e}")
    added, skipped = repo.add_many(good)
    print(f"Imported {added} new, skipped {skipped} duplicate(s), rejected {len(problems)} invalid row(s).")
    for p in problems[:10]:
        print(p)


def cmd_demo(a, repo, today):
    rng = random.Random(7)
    spec = {"food": (150, 900, 0.9), "transport": (40, 400, 0.5), "shopping": (300, 3500, 0.15),
            "entertainment": (200, 1500, 0.2), "bills": (800, 4000, 0.04), "health": (150, 2500, 0.05)}
    rows = []
    for back in range(90):
        day = today - timedelta(days=back)
        for cat, (lo, hi, p) in spec.items():
            if rng.random() < p:
                rows.append(Expense(day, parse_amount(rng.randint(lo, hi)), cat, "demo"))
    added, skipped = repo.add_many(rows)
    for cat, amt in {"food": 12000, "transport": 4000, "entertainment": 3000}.items():
        repo.set_budget(cat, parse_amount(amt))
    print(f"Demo data: {added} expenses added ({skipped} already present). Try:  summary   trend   list --limit 5")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="expense", description="Track expenses, budgets and spending trends.")
    p.add_argument("--db", default=DEFAULT_DB, help=f"database file (default: {DEFAULT_DB})")
    sub = p.add_subparsers(dest="command", metavar="command")

    def add(name, func, help_):
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(func=func)
        return sp

    s = add("add", cmd_add, "record an expense:  add 450 food lunch with team")
    s.add_argument("amount"); s.add_argument("category"); s.add_argument("note", nargs="*")
    s.add_argument("--date", help="YYYY-MM-DD (default: today)")
    s = add("list", cmd_list, "list expenses")
    s.add_argument("--month", help="YYYY-MM"); s.add_argument("--category"); s.add_argument("--limit", type=int)
    s = add("delete", cmd_delete, "delete an expense by id"); s.add_argument("id", type=int)
    s = add("summary", cmd_summary, "monthly breakdown with budgets"); s.add_argument("--month", help="YYYY-MM (default: this month)")
    s = add("trend", cmd_trend, "monthly totals"); s.add_argument("--months", type=int, default=6)
    s = add("budget", cmd_budget, "set or show monthly budgets:  budget food 6000")
    s.add_argument("category", nargs="?"); s.add_argument("amount", nargs="?")
    s = add("export", cmd_export, "write all expenses to CSV"); s.add_argument("file")
    s = add("import", cmd_import, "load expenses from CSV (date,amount,category,note)"); s.add_argument("file")
    add("demo", cmd_demo, "load ~90 days of sample data")
    return p


def main(argv=None, today: date | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()                     # no command (e.g. VS Code Run button) -> help, not an error
        return 0
    repo = Repository(args.db)
    try:
        args.func(args, repo, today or date.today())
        return 0
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    finally:
        repo.close()
