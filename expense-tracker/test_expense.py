import contextlib
import csv
from datetime import date
import io
import tempfile
import unittest
from pathlib import Path

import expense


class ExpenseStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "expenses.sqlite3"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_and_list_preserve_fields_and_default_date(self):
        with expense.ExpenseStore(self.database) as store:
            record_id = store.add("12.50", "food", "lunch")
            records = store.list_recent()

        self.assertEqual(record_id, 1)
        self.assertEqual(records, [{
            "id": 1,
            "amount": "12.50",
            "category": "food",
            "note": "lunch",
            "date": date.today().isoformat(),
        }])

    def test_list_is_newest_date_first_and_honors_limit(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("1", "older", date="2026-01-01")
            store.add("2", "newer", date="2026-02-01")
            store.add("3", "same-day-later", date="2026-02-01")
            records = store.list_recent(limit=2)

        self.assertEqual([record["category"] for record in records], ["same-day-later", "newer"])

    def test_invalid_amount_category_date_and_limit_are_rejected(self):
        with expense.ExpenseStore(self.database) as store:
            for kwargs, message in [
                ({"amount": "0", "category": "food"}, "amount"),
                ({"amount": "abc", "category": "food"}, "amount"),
                ({"amount": "1", "category": "  "}, "category"),
                ({"amount": "1", "category": "food", "date": "2026-99-01"}, "date"),
            ]:
                with self.subTest(message=message):
                    with self.assertRaisesRegex(ValueError, message):
                        store.add(**kwargs)
            with self.assertRaises(ValueError):
                store.list_recent(0)

    def test_search_filters_by_keyword_category_and_date_range(self):
        with expense.ExpenseStore(self.database) as store:
            coffee_id = store.add("4.50", "food", "Morning Coffee", date="2026-01-05")
            store.add("20.00", "food", "Dinner", date="2026-02-10")
            store.add("3.00", "transport", "Coffee shop bus", date="2026-02-15")
            store.add("8.00", "transport", "Train", date="2026-03-01")

            keyword_matches = store.search(keyword="coffee")
            food_in_february = store.search(
                category="FOOD", start_date="2026-02-01", end_date="2026-02-28"
            )
            date_matches = store.search(start_date="2026-01-01", end_date="2026-02-15")

        self.assertEqual([record["id"] for record in keyword_matches], [3, coffee_id])
        self.assertEqual([record["category"] for record in food_in_february], ["food"])
        self.assertEqual(len(date_matches), 3)
        with expense.ExpenseStore(self.database) as store:
            with self.assertRaisesRegex(ValueError, "start date"):
                store.search(start_date="2026-03-01", end_date="2026-02-01")

    def test_delete_removes_only_requested_expense(self):
        with expense.ExpenseStore(self.database) as store:
            first_id = store.add("4.50", "food", date="2026-01-05")
            second_id = store.add("8.00", "transport", date="2026-01-06")
            self.assertTrue(store.delete(first_id))
            self.assertFalse(store.delete(first_id))
            self.assertEqual([record["id"] for record in store.list_recent()], [second_id])
            with self.assertRaisesRegex(ValueError, "positive integer"):
                store.delete("invalid")

    def test_core_workflow_covers_add_search_stats_budget_and_delete(self):
        with expense.ExpenseStore(self.database) as store:
            lunch_id = store.add("25.00", "food", "team lunch", date="2026-12-10")
            store.add("10.00", "transport", "subway", date="2026-12-11")

            matches = store.search(keyword="LUNCH")
            self.assertEqual([record["id"] for record in matches], [lunch_id])

            summary = store.stats("2026-12")
            self.assertEqual(summary["total"], "35.00")
            self.assertEqual(store.set_budget("2026-12", "40.00"), "40.00")
            self.assertEqual(store.get_budget("2026-12"), "40.00")

            self.assertTrue(store.delete(lunch_id))
            self.assertEqual(store.search(keyword="LUNCH"), [])

    def test_render_category_report_scales_text_bars(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("60.00", "food", date="2026-12-10")
            store.add("30.00", "transport", date="2026-12-11")
            store.add("10.00", "bills", date="2026-12-12")
            summary = store.stats("2026-12")

        report = expense.render_category_report(summary, width=10)
        self.assertEqual(
            report,
            "Expense report by category\n"
            "Total\t100.00\n"
            "CATEGORY\tAMOUNT\tSHARE\tBAR\n"
            "food\t60.00\t60.00%\t##########\n"
            "transport\t30.00\t30.00%\t#####\n"
            "bills\t10.00\t10.00%\t#",
        )
        with self.assertRaisesRegex(ValueError, "width"):
            expense.render_category_report(summary, width=0)

    def test_stats_summarize_total_months_and_category_shares(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("30.00", "food", date="2026-01-05")
            store.add("10.00", "transport", date="2026-01-20")
            store.add("20.00", "food", date="2026-02-03")
            store.add("15.00", "transport", date="2026-02-10")
            summary = store.stats()

        self.assertEqual(summary["total"], "75.00")
        self.assertEqual(
            summary["by_month"],
            [
                {"month": "2026-02", "amount": "35.00"},
                {"month": "2026-01", "amount": "40.00"},
            ],
        )
        self.assertEqual(
            summary["by_category"],
            [
                {"category": "food", "amount": "50.00", "percentage": "66.67%"},
                {"category": "transport", "amount": "25.00", "percentage": "33.33%"},
            ],
        )

    def test_stats_can_filter_to_one_month(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("30.00", "food", date="2026-01-05")
            store.add("20.00", "food", date="2026-02-03")
            store.add("15.00", "transport", date="2026-02-10")
            summary = store.stats("2026-02")

        self.assertEqual(summary["total"], "35.00")
        self.assertEqual(summary["by_month"], [{"month": "2026-02", "amount": "35.00"}])
        self.assertEqual(
            summary["by_category"],
            [
                {"category": "food", "amount": "20.00", "percentage": "57.14%"},
                {"category": "transport", "amount": "15.00", "percentage": "42.86%"},
            ],
        )
        with self.assertRaisesRegex(ValueError, "month"):
            store.stats("2026-13")

    def test_monthly_budget_can_be_set_and_replaced(self):
        with expense.ExpenseStore(self.database) as store:
            self.assertEqual(store.set_budget("2026-02", "100.00"), "100.00")
            self.assertEqual(store.get_budget("2026-02"), "100.00")
            self.assertEqual(store.set_budget("2026-02", "125.50"), "125.50")
            self.assertEqual(store.get_budget("2026-02"), "125.50")
            self.assertEqual(store.list_budgets(), [{"month": "2026-02", "amount": "125.50"}])

            with self.assertRaisesRegex(ValueError, "month"):
                store.set_budget("2026-13", "100")
            with self.assertRaisesRegex(ValueError, "budget"):
                store.set_budget("2026-02", "-1")

    def test_export_import_round_trip_preserves_expenses(self):
        csv_file = Path(self.temp_dir.name) / "expenses.csv"
        with expense.ExpenseStore(self.database) as source:
            source.add("12.50", "food", "lunch, with tea", date="2026-01-05")
            source.add("8.00", "transport", "bus\nride", date="2026-02-10")
            expected = source.list_recent(limit=10)
            self.assertEqual(source.export_csv(csv_file), 2)

        with csv_file.open(newline="", encoding="utf-8") as exported:
            reader = csv.DictReader(exported)
            self.assertEqual(reader.fieldnames, ["amount", "category", "note", "date"])
            rows = list(reader)
        self.assertEqual(rows[0]["note"], "lunch, with tea")
        self.assertEqual(rows[1]["note"], "bus\nride")

        imported_database = Path(self.temp_dir.name) / "imported.sqlite3"
        with expense.ExpenseStore(imported_database) as target:
            self.assertEqual(target.import_csv(csv_file), 2)
            actual = target.list_recent(limit=10)

        self.assertEqual(actual, expected)

    def test_import_rejects_invalid_csv_without_partial_rows(self):
        csv_file = Path(self.temp_dir.name) / "invalid.csv"
        csv_file.write_text(
            "amount,category,note,date\n"
            "10.00,food,valid,2026-01-01\n"
            "bad,food,invalid,2026-01-02\n",
            encoding="utf-8",
        )

        with expense.ExpenseStore(self.database) as store:
            with self.assertRaisesRegex(ValueError, "row 3"):
                store.import_csv(csv_file)
            self.assertEqual(store.list_recent(), [])

    def test_stats_budget_status_reports_remaining_and_over_budget(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("75.00", "food", date="2026-02-03")
            store.set_budget("2026-02", "100.00")

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = expense.main(["stats", "--db", str(self.database), "--month", "2026-02"])

        self.assertEqual(result, 0)
        self.assertIn("Budget status\n", output.getvalue())
        self.assertIn("2026-02\t100.00\t75.00\t25.00\tOK", output.getvalue())

        with expense.ExpenseStore(self.database) as store:
            store.set_budget("2026-02", "50.00")

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = expense.main(["stats", "--db", str(self.database), "--month", "2026-02"])

        self.assertEqual(result, 0)
        self.assertIn(
            "2026-02\t50.00\t75.00\t-25.00\tWARNING: over budget by 25.00",
            output.getvalue(),
        )

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = expense.main(["stats", "--db", str(self.database)])

        self.assertEqual(result, 0)
        self.assertIn(
            "2026-02\t50.00\t75.00\t-25.00\tWARNING: over budget by 25.00",
            output.getvalue(),
        )


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = str(Path(self.temp_dir.name) / "expenses.sqlite3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_and_list_commands(self):
        add_output = io.StringIO()
        with contextlib.redirect_stdout(add_output):
            result = expense.main([
                "--db", self.database, "add", "8.00", "transport", "bus ride",
                "--date", "2026-12-20",
            ])
        self.assertEqual(result, 0)
        self.assertIn("Added expense #1", add_output.getvalue())

        list_output = io.StringIO()
        with contextlib.redirect_stdout(list_output):
            result = expense.main(["list", "--db", self.database])
        self.assertEqual(result, 0)
        output = list_output.getvalue()
        self.assertIn("ID\tDATE\tAMOUNT\tCATEGORY\tNOTE", output)
        self.assertIn("2026-12-20\t8.00\ttransport\tbus ride", output)

    def test_stats_command_prints_total_months_and_category_shares(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("30.00", "food", date="2026-01-05")
            store.add("10.00", "transport", date="2026-01-20")
            store.add("20.00", "food", date="2026-02-03")

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = expense.main(["stats", "--db", self.database])

        self.assertEqual(result, 0)
        self.assertEqual(
            output.getvalue(),
            "Total\t60.00\n"
            "By month\n"
            "MONTH\tAMOUNT\n"
            "2026-02\t20.00\n"
            "2026-01\t40.00\n"
            "By category\n"
            "CATEGORY\tAMOUNT\tSHARE\n"
            "food\t50.00\t83.33%\n"
            "transport\t10.00\t16.67%\n",
        )

    def test_budget_command_sets_monthly_budget(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = expense.main(["budget", "2026-12", "500.00", "--db", self.database])

        self.assertEqual(result, 0)
        self.assertEqual(output.getvalue(), "Budget for 2026-12 set to 500.00\n")
        with expense.ExpenseStore(self.database) as store:
            self.assertEqual(store.get_budget("2026-12"), "500.00")

    def test_export_and_import_commands_round_trip(self):
        csv_file = Path(self.temp_dir.name) / "expenses.csv"
        with expense.ExpenseStore(self.database) as source:
            source.add("9.90", "food", "dinner", date="2026-12-20")

        export_output = io.StringIO()
        with contextlib.redirect_stdout(export_output):
            result = expense.main(["export", str(csv_file), "--db", self.database])
        self.assertEqual(result, 0)
        self.assertIn("Exported 1 expenses", export_output.getvalue())

        imported_database = str(Path(self.temp_dir.name) / "imported.sqlite3")
        import_output = io.StringIO()
        with contextlib.redirect_stdout(import_output):
            result = expense.main(["import", str(csv_file), "--db", imported_database])
        self.assertEqual(result, 0)
        self.assertIn("Imported 1 expenses", import_output.getvalue())
        with expense.ExpenseStore(imported_database) as target:
            self.assertEqual(target.list_recent()[0]["category"], "food")
            self.assertEqual(target.list_recent()[0]["amount"], "9.90")

    def test_search_and_delete_commands_require_confirmation(self):
        with expense.ExpenseStore(self.database) as store:
            expense_id = store.add("9.90", "food", "lunch", date="2026-12-20")
            store.add("4.00", "transport", "bus", date="2026-12-21")

        search_output = io.StringIO()
        with contextlib.redirect_stdout(search_output):
            result = expense.main([
                "search", "--keyword", "LUNCH", "--from", "2026-12-01",
                "--to", "2026-12-31", "--db", self.database,
            ])
        self.assertEqual(result, 0)
        self.assertIn(f"{expense_id}\t2026-12-20\t9.90\tfood\tlunch", search_output.getvalue())

        error_output = io.StringIO()
        with contextlib.redirect_stderr(error_output):
            result = expense.main(["delete", str(expense_id), "--db", self.database])
        self.assertEqual(result, 2)
        self.assertIn("requires --yes", error_output.getvalue())
        with expense.ExpenseStore(self.database) as store:
            self.assertIsNotNone(store.list_recent())

        delete_output = io.StringIO()
        with contextlib.redirect_stdout(delete_output):
            result = expense.main([
                "delete", str(expense_id), "--confirm", "--db", self.database
            ])
        self.assertEqual(result, 0)
        self.assertIn(f"Deleted expense #{expense_id}", delete_output.getvalue())
        with expense.ExpenseStore(self.database) as store:
            self.assertEqual([record["category"] for record in store.list_recent()], ["transport"])

    def test_report_command_prints_category_chart(self):
        with expense.ExpenseStore(self.database) as store:
            store.add("60.00", "food", date="2026-12-10")
            store.add("30.00", "transport", date="2026-12-11")

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = expense.main([
                "report", "--month", "2026-12", "--width", "10",
                "--db", self.database,
            ])

        self.assertEqual(result, 0)
        self.assertEqual(
            output.getvalue(),
            "Expense report by category\n"
            "Total\t90.00\n"
            "CATEGORY\tAMOUNT\tSHARE\tBAR\n"
            "food\t60.00\t66.67%\t##########\n"
            "transport\t30.00\t33.33%\t#####\n",
        )


if __name__ == "__main__":
    unittest.main()
