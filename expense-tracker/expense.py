#!/usr/bin/env python3
"""A small command-line personal expense tracker backed by SQLite.

Examples::

    python expense.py add 12.50 food "lunch"
    python expense.py add 8.00 transport --note "bus" --date 2026-12-27
    python expense.py list --limit 10
    python expense.py stats
    python expense.py stats --month 2026-12
    python expense.py budget 2026-12 500
    python expense.py export expenses.csv
    python expense.py import expenses.csv
    python expense.py search --keyword lunch --from 2026-12-01 --to 2026-12-31
    python expense.py delete 3 --yes
    python expense.py report --month 2026-12

The database is stored in ``expenses.db`` next to this script by default.  A
different path can be supplied with ``--db`` or the ``EXPENSE_DB`` environment
variable.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date as Date
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
import sqlite3
import sys
from collections import defaultdict
from typing import Any


DEFAULT_DB_PATH = Path(__file__).with_name("expenses.db")
CSV_FIELDS = ("amount", "category", "note", "date")


def normalize_amount(value: Any) -> str:
    """Validate an amount and return a lossless, SQLite-friendly string."""

    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise ValueError("amount must be a positive number") from None

    if not amount.is_finite() or amount <= 0:
        raise ValueError("amount must be a positive number")
    return format(amount, "f")


def normalize_budget_amount(value: Any) -> str:
    """Validate a non-negative monthly budget."""

    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise ValueError("budget must be a non-negative number") from None

    if not amount.is_finite() or amount < 0:
        raise ValueError("budget must be a non-negative number")
    return format(amount, "f")


def normalize_date(value: Any | None) -> str:
    """Validate an ISO date, defaulting to today."""

    if value is None or value == "":
        return Date.today().isoformat()
    if isinstance(value, Date):
        return value.isoformat()
    try:
        return Date.fromisoformat(str(value)).isoformat()
    except (TypeError, ValueError):
        raise ValueError("date must use YYYY-MM-DD format") from None


def normalize_month(value: Any | None) -> str | None:
    """Validate an optional ``YYYY-MM`` month filter."""

    if value is None or value == "":
        return None
    month = str(value).strip()
    if len(month) != 7 or month[4] != "-":
        raise ValueError("month must use YYYY-MM format")
    try:
        Date.fromisoformat(f"{month}-01")
    except ValueError:
        raise ValueError("month must use YYYY-MM format") from None
    return month


def format_decimal(value: Decimal) -> str:
    """Render a Decimal without scientific notation."""

    return format(value, "f")


def format_percentage(value: Decimal, total: Decimal) -> str:
    """Render a category share rounded to two decimal places."""

    if total == 0:
        return "0.00%"
    percentage = (value * Decimal("100") / total).quantize(Decimal("0.01"))
    return f"{percentage:.2f}%"


def render_category_report(summary: dict[str, Any], width: int = 40) -> str:
    """Render a text bar chart from a stats summary."""

    if isinstance(width, bool) or int(width) != width or int(width) <= 0:
        raise ValueError("report width must be a positive integer")
    normalized_width = int(width)
    lines = [
        "Expense report by category",
        f"Total\t{summary['total']}",
    ]
    categories = summary["by_category"]
    if not categories:
        lines.append("No expenses recorded.")
        return "\n".join(lines)

    maximum = max(Decimal(record["amount"]) for record in categories)
    lines.append("CATEGORY\tAMOUNT\tSHARE\tBAR")
    for record in categories:
        amount = Decimal(record["amount"])
        bar_length = max(1, int(amount / maximum * normalized_width))
        lines.append(
            f"{record['category']}\t{record['amount']}\t{record['percentage']}"
            f"\t{'#' * bar_length}"
        )
    return "\n".join(lines)


class ExpenseStore:
    """SQLite storage for expenses.

    The store owns one connection and can be used as a context manager.  The
    amount is stored as text so values such as ``10.00`` are not changed by
    floating-point conversion.
    """

    def __init__(self, database: str | os.PathLike[str] = DEFAULT_DB_PATH):
        self.database = str(database)
        self.connection = sqlite3.connect(self.database)
        self.connection.row_factory = sqlite3.Row
        self._create_schema()

    def _create_schema(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount TEXT NOT NULL,
                category TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                date TEXT NOT NULL
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                month TEXT PRIMARY KEY,
                amount TEXT NOT NULL
            )
            """
        )
        self.connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date DESC, id DESC)"
        )
        self.connection.commit()

    def add(
        self,
        amount: Any,
        category: str,
        note: str = "",
        date: Any | None = None,
    ) -> int:
        """Add an expense and return its generated id."""

        normalized_amount = normalize_amount(amount)
        normalized_category = "" if category is None else str(category).strip()
        if not normalized_category:
            raise ValueError("category cannot be empty")
        normalized_note = "" if note is None else str(note).strip()
        normalized_date = normalize_date(date)

        cursor = self.connection.execute(
            "INSERT INTO expenses (amount, category, note, date) VALUES (?, ?, ?, ?)",
            (normalized_amount, normalized_category, normalized_note, normalized_date),
        )
        self.connection.commit()
        return int(cursor.lastrowid)

    def list_recent(self, limit: int = 10) -> list[dict[str, Any]]:
        """Return the most recent expenses, newest date first."""

        if isinstance(limit, bool) or int(limit) != limit or int(limit) <= 0:
            raise ValueError("limit must be a positive integer")
        rows = self.connection.execute(
            """
            SELECT id, amount, category, note, date
            FROM expenses
            ORDER BY date DESC, id DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
        return [dict(row) for row in rows]

    def search(
        self,
        keyword: str | None = None,
        category: str | None = None,
        start_date: Any | None = None,
        end_date: Any | None = None,
    ) -> list[dict[str, Any]]:
        """Search expenses by text, category, and an inclusive date range.

        ``keyword`` is matched case-insensitively against category and note.
        Any supplied filters are combined with AND semantics.
        """

        normalized_start = normalize_date(start_date) if start_date else None
        normalized_end = normalize_date(end_date) if end_date else None
        if normalized_start and normalized_end and normalized_start > normalized_end:
            raise ValueError("start date cannot be after end date")

        query = """
            SELECT id, amount, category, note, date
            FROM expenses
            WHERE 1 = 1
        """
        parameters: list[str] = []
        if keyword and str(keyword).strip():
            escaped_keyword = (
                str(keyword)
                .strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped_keyword}%"
            query += (
                " AND (LOWER(category) LIKE LOWER(?) ESCAPE '\\'"
                " OR LOWER(note) LIKE LOWER(?) ESCAPE '\\')"
            )
            parameters.extend((pattern, pattern))
        if category and str(category).strip():
            query += " AND LOWER(category) = LOWER(?)"
            parameters.append(str(category).strip())
        if normalized_start:
            query += " AND date >= ?"
            parameters.append(normalized_start)
        if normalized_end:
            query += " AND date <= ?"
            parameters.append(normalized_end)
        query += " ORDER BY date DESC, id DESC"

        rows = self.connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def delete(self, expense_id: Any) -> bool:
        """Delete one expense by id and return whether a row was removed."""

        try:
            normalized_id = int(str(expense_id).strip())
        except (TypeError, ValueError):
            raise ValueError("expense id must be a positive integer") from None
        if normalized_id <= 0:
            raise ValueError("expense id must be a positive integer")

        cursor = self.connection.execute(
            "DELETE FROM expenses WHERE id = ?", (normalized_id,)
        )
        self.connection.commit()
        return cursor.rowcount > 0

    def export_csv(self, filename: str | os.PathLike[str]) -> int:
        """Export all expenses to a UTF-8 CSV file and return the row count."""

        rows = self.connection.execute(
            """
            SELECT amount, category, note, date
            FROM expenses
            ORDER BY id ASC
            """
        ).fetchall()
        with open(filename, "w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(dict(row) for row in rows)
        return len(rows)

    def import_csv(self, filename: str | os.PathLike[str]) -> int:
        """Validate and import expenses from a UTF-8 CSV file.

        The import uses the same amount, category, and date normalization as
        ``add``.  Rows are validated before any database changes are made.
        """

        records: list[tuple[str, str, str, str]] = []
        with open(filename, "r", newline="", encoding="utf-8-sig") as source:
            reader = csv.DictReader(source)
            fieldnames = reader.fieldnames or []
            missing = [field for field in CSV_FIELDS if field not in fieldnames]
            if missing:
                raise ValueError(
                    "CSV is missing required columns: " + ", ".join(missing)
                )

            for row_number, row in enumerate(reader, start=2):
                try:
                    amount = normalize_amount(row.get("amount"))
                    category = row.get("category")
                    if category is None or not str(category).strip():
                        raise ValueError("category cannot be empty")
                    category = str(category).strip()
                    note = "" if row.get("note") is None else str(row["note"]).strip()
                    expense_date = normalize_date(row.get("date"))
                except ValueError as error:
                    raise ValueError(f"invalid CSV row {row_number}: {error}") from None
                records.append((amount, category, note, expense_date))

        with self.connection:
            self.connection.executemany(
                """
                INSERT INTO expenses (amount, category, note, date)
                VALUES (?, ?, ?, ?)
                """,
                records,
            )
        return len(records)

    def set_budget(self, month: str, amount: Any) -> str:
        """Set or replace the budget for one ``YYYY-MM`` month."""

        normalized_month = normalize_month(month)
        if normalized_month is None:
            raise ValueError("month is required")
        normalized_amount = normalize_budget_amount(amount)
        updated = self.connection.execute(
            "UPDATE budgets SET amount = ? WHERE month = ?",
            (normalized_amount, normalized_month),
        )
        if updated.rowcount == 0:
            self.connection.execute(
                "INSERT INTO budgets (month, amount) VALUES (?, ?)",
                (normalized_month, normalized_amount),
            )
        self.connection.commit()
        return normalized_amount

    def get_budget(self, month: str) -> str | None:
        """Return one month's budget, or ``None`` when it is not set."""

        normalized_month = normalize_month(month)
        if normalized_month is None:
            raise ValueError("month is required")
        row = self.connection.execute(
            "SELECT amount FROM budgets WHERE month = ?", (normalized_month,)
        ).fetchone()
        return None if row is None else str(row["amount"])

    def list_budgets(self) -> list[dict[str, str]]:
        """Return all monthly budgets, newest month first."""

        rows = self.connection.execute(
            "SELECT month, amount FROM budgets ORDER BY month DESC"
        ).fetchall()
        return [dict(row) for row in rows]

    def stats(self, month: str | None = None) -> dict[str, Any]:
        """Return total, monthly totals, and category shares.

        When ``month`` is provided, only expenses from that ``YYYY-MM`` month
        are included.  Amounts are summed with Decimal so the result does not
        depend on SQLite floating-point conversion.
        """

        normalized_month = normalize_month(month)
        query = "SELECT amount, category, substr(date, 1, 7) AS month FROM expenses"
        parameters: tuple[str, ...] = ()
        if normalized_month is not None:
            query += " WHERE substr(date, 1, 7) = ?"
            parameters = (normalized_month,)

        rows = self.connection.execute(query, parameters).fetchall()
        total = Decimal("0")
        monthly_totals: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        category_totals: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        for row in rows:
            amount = Decimal(str(row["amount"]))
            total += amount
            monthly_totals[row["month"]] += amount
            category_totals[row["category"]] += amount

        return {
            "total": format_decimal(total),
            "by_month": [
                {"month": key, "amount": format_decimal(monthly_totals[key])}
                for key in sorted(monthly_totals, reverse=True)
            ],
            "by_category": [
                {
                    "category": key,
                    "amount": format_decimal(value),
                    "percentage": format_percentage(value, total),
                }
                for key, value in sorted(
                    category_totals.items(), key=lambda item: (-item[1], item[0])
                )
            ],
        }

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "ExpenseStore":
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        self.close()


def add_expense(
    database: str | os.PathLike[str],
    amount: Any,
    category: str,
    note: str = "",
    date: Any | None = None,
) -> int:
    """Convenience function for adding one expense."""

    with ExpenseStore(database) as store:
        return store.add(amount, category, note, date)


def list_expenses(
    database: str | os.PathLike[str], limit: int = 10
) -> list[dict[str, Any]]:
    """Convenience function for reading recent expenses."""

    with ExpenseStore(database) as store:
        return store.list_recent(limit)


def search_expenses(
    database: str | os.PathLike[str],
    keyword: str | None = None,
    category: str | None = None,
    start_date: Any | None = None,
    end_date: Any | None = None,
) -> list[dict[str, Any]]:
    """Convenience function for searching expenses."""

    with ExpenseStore(database) as store:
        return store.search(keyword, category, start_date, end_date)


def delete_expense(database: str | os.PathLike[str], expense_id: Any) -> bool:
    """Convenience function for deleting one expense."""

    with ExpenseStore(database) as store:
        return store.delete(expense_id)


def stats_expenses(
    database: str | os.PathLike[str], month: str | None = None
) -> dict[str, Any]:
    """Convenience function for reading expense statistics."""

    with ExpenseStore(database) as store:
        return store.stats(month)


def set_monthly_budget(
    database: str | os.PathLike[str], month: str, amount: Any
) -> str:
    """Convenience function for setting one month's budget."""

    with ExpenseStore(database) as store:
        return store.set_budget(month, amount)


def export_expenses(
    database: str | os.PathLike[str], filename: str | os.PathLike[str]
) -> int:
    """Convenience function for exporting expenses to CSV."""

    with ExpenseStore(database) as store:
        return store.export_csv(filename)


def import_expenses(
    database: str | os.PathLike[str], filename: str | os.PathLike[str]
) -> int:
    """Convenience function for importing expenses from CSV."""

    with ExpenseStore(database) as store:
        return store.import_csv(filename)


def report_expenses(
    database: str | os.PathLike[str],
    month: str | None = None,
    width: int = 40,
) -> str:
    """Convenience function for rendering a category report."""

    with ExpenseStore(database) as store:
        return render_category_report(store.stats(month), width)


def _build_parser() -> argparse.ArgumentParser:
    default_database = os.environ.get("EXPENSE_DB", str(DEFAULT_DB_PATH))
    parser = argparse.ArgumentParser(description="Record and review personal expenses.")
    parser.add_argument(
        "--db",
        default=default_database,
        help="SQLite database path (default: %(default)s)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="record one expense")
    add_parser.add_argument("amount", help="positive amount, for example 12.50")
    add_parser.add_argument("category", help="expense category")
    add_parser.add_argument(
        "note_positional",
        nargs="?",
        help="optional note (or use --note)",
    )
    add_parser.add_argument("--note", dest="note_option", help="optional note")
    add_parser.add_argument(
        "--date",
        "-d",
        dest="expense_date",
        help="expense date in YYYY-MM-DD format (default: today)",
    )
    # Accepting --db after the command is convenient in shell scripts while
    # preserving the conventional global form, ``expense.py --db FILE add``.
    add_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    list_parser = subparsers.add_parser("list", help="list recent expenses")
    list_parser.add_argument(
        "--limit",
        "-n",
        type=int,
        default=10,
        help="number of records to show (default: %(default)s)",
    )
    list_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    stats_parser = subparsers.add_parser("stats", help="summarize expenses")
    stats_parser.add_argument(
        "--month",
        "-m",
        help="only include expenses from YYYY-MM",
    )
    stats_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    budget_parser = subparsers.add_parser("budget", help="set a monthly budget")
    budget_parser.add_argument("month", help="budget month in YYYY-MM format")
    budget_parser.add_argument("amount", help="non-negative monthly budget")
    budget_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    export_parser = subparsers.add_parser("export", help="export expenses to CSV")
    export_parser.add_argument("filename", help="CSV output file")
    export_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    import_parser = subparsers.add_parser("import", help="import expenses from CSV")
    import_parser.add_argument("filename", help="CSV input file")
    import_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    search_parser = subparsers.add_parser("search", help="search expenses")
    search_parser.add_argument("--keyword", "-k", help="text in category or note")
    search_parser.add_argument("--category", "-c", help="exact category, ignoring case")
    search_parser.add_argument(
        "--from",
        "--start",
        "--start-date",
        dest="start_date",
        help="inclusive start date in YYYY-MM-DD format",
    )
    search_parser.add_argument(
        "--to",
        "--end",
        "--end-date",
        dest="end_date",
        help="inclusive end date in YYYY-MM-DD format",
    )
    search_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    delete_parser = subparsers.add_parser("delete", help="delete one expense")
    delete_parser.add_argument("expense_id", help="expense id")
    delete_parser.add_argument(
        "--yes",
        "--confirm",
        "-y",
        dest="confirmed",
        action="store_true",
        help="confirm deletion",
    )
    delete_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    report_parser = subparsers.add_parser("report", help="show a category bar chart")
    report_parser.add_argument(
        "--month",
        "-m",
        help="only include expenses from YYYY-MM",
    )
    report_parser.add_argument(
        "--width",
        type=int,
        default=40,
        help="maximum bar width (default: %(default)s)",
    )
    report_parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    return parser


def _format_amount(value: str) -> str:
    """Keep the stored precision while ensuring a useful display value."""

    return value


def _print_records(records: list[dict[str, Any]]) -> None:
    if not records:
        print("No expenses recorded.")
        return
    print("ID\tDATE\tAMOUNT\tCATEGORY\tNOTE")
    for record in records:
        print(
            f"{record['id']}\t{record['date']}\t{_format_amount(record['amount'])}"
            f"\t{record['category']}\t{record['note']}"
        )


def _print_stats(
    summary: dict[str, Any], budget_statuses: list[dict[str, str]] | None = None
) -> None:
    print(f"Total\t{summary['total']}")
    print("By month")
    if summary["by_month"]:
        print("MONTH\tAMOUNT")
        for record in summary["by_month"]:
            print(f"{record['month']}\t{record['amount']}")
    else:
        print("No expenses recorded.")

    if budget_statuses:
        print("Budget status")
        print("MONTH\tBUDGET\tSPENT\tREMAINING\tSTATUS")
        for status in budget_statuses:
            print(
                f"{status['month']}\t{status['budget']}\t{status['spent']}"
                f"\t{status['remaining']}\t{status['status']}"
            )

    print("By category")
    if summary["by_category"]:
        print("CATEGORY\tAMOUNT\tSHARE")
        for record in summary["by_category"]:
            print(
                f"{record['category']}\t{record['amount']}\t{record['percentage']}"
            )
    else:
        print("No expenses recorded.")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "add":
            note = args.note_option if args.note_option is not None else args.note_positional or ""
            with ExpenseStore(args.db) as store:
                record_id = store.add(
                    args.amount,
                    args.category,
                    note,
                    args.expense_date,
                )
            shown_date = normalize_date(args.expense_date)
            print(
                f"Added expense #{record_id}: {normalize_amount(args.amount)} "
                f"{args.category.strip()} ({shown_date})"
                + (f" - {note.strip()}" if note.strip() else "")
            )
        elif args.command == "list":
            with ExpenseStore(args.db) as store:
                records = store.list_recent(args.limit)
            _print_records(records)
        elif args.command == "stats":
            with ExpenseStore(args.db) as store:
                normalized_month = normalize_month(args.month)
                summary = store.stats(normalized_month)
                monthly_spent = {
                    record["month"]: Decimal(record["amount"])
                    for record in summary["by_month"]
                }
                budget_records = (
                    store.list_budgets()
                    if normalized_month is None
                    else (
                        [{"month": normalized_month, "amount": budget}]
                        if (budget := store.get_budget(normalized_month)) is not None
                        else []
                    )
                )
            budget_statuses = []
            for budget_record in budget_records:
                budget_amount = Decimal(budget_record["amount"])
                spent = monthly_spent.get(budget_record["month"], Decimal("0"))
                remaining = budget_amount - spent
                if remaining < 0:
                    status = f"WARNING: over budget by {format_decimal(-remaining)}"
                else:
                    status = "OK"
                budget_statuses.append(
                    {
                        "month": budget_record["month"],
                        "budget": format_decimal(budget_amount),
                        "spent": format_decimal(spent),
                        "remaining": format_decimal(remaining),
                        "status": status,
                    }
                )
            _print_stats(summary, budget_statuses)
        elif args.command == "budget":
            normalized_month = normalize_month(args.month)
            with ExpenseStore(args.db) as store:
                normalized_amount = store.set_budget(normalized_month, args.amount)
            print(f"Budget for {normalized_month} set to {normalized_amount}")
        elif args.command == "export":
            with ExpenseStore(args.db) as store:
                count = store.export_csv(args.filename)
            print(f"Exported {count} expenses to {args.filename}")
        elif args.command == "import":
            with ExpenseStore(args.db) as store:
                count = store.import_csv(args.filename)
            print(f"Imported {count} expenses from {args.filename}")
        elif args.command == "search":
            with ExpenseStore(args.db) as store:
                records = store.search(
                    keyword=args.keyword,
                    category=args.category,
                    start_date=args.start_date,
                    end_date=args.end_date,
                )
            _print_records(records)
        elif args.command == "delete":
            if not args.confirmed:
                raise ValueError("delete requires --yes confirmation")
            with ExpenseStore(args.db) as store:
                deleted = store.delete(args.expense_id)
            if not deleted:
                raise ValueError(f"expense #{args.expense_id} was not found")
            print(f"Deleted expense #{args.expense_id}")
        elif args.command == "report":
            with ExpenseStore(args.db) as store:
                summary = store.stats(args.month)
            print(render_category_report(summary, args.width))
    except (OSError, csv.Error, sqlite3.Error, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
