# Expense Tracker (pure Python CLI)

Track spending, set monthly budgets and see where your money goes. **No dependencies** - only the
Python standard library (`argparse`, `sqlite3`, `decimal`, `csv`, `dataclasses`). Python 3.9+.

## Use it (Windows PowerShell, from this folder)
```powershell
python expense.py demo                       # load 90 days of sample data
python expense.py summary                    # this month by category, budgets, projection
python expense.py add 450 food lunch with team
python expense.py add 1200 shopping shoes --date 2026-11-28
python expense.py list --month 2026-11 --category food
python expense.py budget food 12000          # monthly budget (shows OVER in the summary)
python expense.py trend --months 6
python expense.py export my_expenses.csv     # and:  python expense.py import my_expenses.csv
python expense.py delete 3
python expense.py                            # no command = help
```
Data lives in `~/.expense_tracker.db`; use `--db file.db` or the `EXPENSE_DB` environment variable to change it.

## Tests
```powershell
python -m unittest discover -s tests -v
```

## Structure
| File | Role |
|---|---|
| `tracker/models.py` | `Expense` dataclass, strict parsing/validation; money stored as integer cents (no float errors) |
| `tracker/db.py` | `Repository`: SQLite schema, parameterized queries, transactional bulk insert with de-duplication |
| `tracker/report.py` | Text tables, bar charts, monthly summary with budget usage, month-over-month change, projection |
| `tracker/cli.py` | argparse sub-commands, clean `error:` messages and exit codes instead of tracebacks |
| `tests/test_tracker.py` | 7 `unittest` tests (parsing, workflow, budgets, CSV round-trip, idempotent demo) |

## Ideas to extend
Recurring expenses, multiple currencies, a `--json` output flag, a Flask/Streamlit front end on top of `Repository`.
