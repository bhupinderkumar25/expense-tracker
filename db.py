"""SQLite persistence."""
from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from .models import Expense

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spent_on TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    category TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_expenses_date ON expenses(spent_on);
CREATE TABLE IF NOT EXISTS budgets (
    category TEXT PRIMARY KEY,
    monthly_cents INTEGER NOT NULL CHECK (monthly_cents > 0)
);
"""


class Repository:
    def __init__(self, path):
        if str(path) != ":memory:":
            Path(path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path) if str(path) == ":memory:" else str(Path(path).expanduser()))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    @staticmethod
    def _row(r) -> Expense:
        return Expense(date.fromisoformat(r["spent_on"]), r["amount_cents"], r["category"], r["note"], r["id"])

    def add(self, e: Expense) -> int:
        with self.conn:
            cur = self.conn.execute("INSERT INTO expenses (spent_on, amount_cents, category, note) VALUES (?,?,?,?)",
                                    (e.spent_on.isoformat(), e.amount_cents, e.category, e.note))
        return cur.lastrowid

    def add_many(self, expenses) -> tuple[int, int]:
        """Insert in one transaction, skipping exact duplicates. Returns (added, skipped)."""
        added = skipped = 0
        with self.conn:
            for e in expenses:
                dup = self.conn.execute(
                    "SELECT 1 FROM expenses WHERE spent_on=? AND amount_cents=? AND category=? AND note=?",
                    (e.spent_on.isoformat(), e.amount_cents, e.category, e.note)).fetchone()
                if dup:
                    skipped += 1
                    continue
                self.conn.execute("INSERT INTO expenses (spent_on, amount_cents, category, note) VALUES (?,?,?,?)",
                                  (e.spent_on.isoformat(), e.amount_cents, e.category, e.note))
                added += 1
        return added, skipped

    def delete(self, expense_id: int) -> bool:
        with self.conn:
            return self.conn.execute("DELETE FROM expenses WHERE id=?", (expense_id,)).rowcount > 0

    def list(self, start: date | None = None, end: date | None = None, category: str | None = None,
             limit: int | None = None) -> list[Expense]:
        sql, args = "SELECT * FROM expenses WHERE 1=1", []
        if start:
            sql += " AND spent_on >= ?"; args.append(start.isoformat())
        if end:
            sql += " AND spent_on < ?"; args.append(end.isoformat())
        if category:
            sql += " AND category = ?"; args.append(category)
        sql += " ORDER BY spent_on DESC, id DESC"
        if limit:
            sql += " LIMIT ?"; args.append(limit)
        return [self._row(r) for r in self.conn.execute(sql, args)]

    def total(self, start: date, end: date) -> int:
        return self.conn.execute("SELECT COALESCE(SUM(amount_cents),0) FROM expenses WHERE spent_on >= ? AND spent_on < ?",
                                 (start.isoformat(), end.isoformat())).fetchone()[0]

    def category_totals(self, start: date, end: date) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT category, SUM(amount_cents) AS c FROM expenses WHERE spent_on >= ? AND spent_on < ? "
            "GROUP BY category ORDER BY c DESC", (start.isoformat(), end.isoformat()))
        return {r["category"]: r["c"] for r in rows}

    def monthly_totals(self, n: int) -> list[tuple[str, int]]:
        rows = self.conn.execute("SELECT substr(spent_on,1,7) AS m, SUM(amount_cents) AS c FROM expenses "
                                 "GROUP BY m ORDER BY m DESC LIMIT ?", (n,)).fetchall()
        return [(r["m"], r["c"]) for r in reversed(rows)]

    def set_budget(self, category: str, cents: int):
        with self.conn:
            self.conn.execute("INSERT INTO budgets VALUES (?,?) ON CONFLICT(category) DO UPDATE SET monthly_cents=excluded.monthly_cents",
                              (category, cents))

    def budgets(self) -> dict[str, int]:
        return {r["category"]: r["monthly_cents"] for r in self.conn.execute("SELECT * FROM budgets ORDER BY category")}
