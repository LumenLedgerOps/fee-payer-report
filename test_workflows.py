import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import report


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("example.json").read_text())
        self.rows = self.data.get("_embedded", {}).get("records", [])

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "report.py", *args],
            check=False,
            input=json.dumps(self.data),
            text=True,
            capture_output=True,
        )

    def test_invalid_input_writes_no_report(self):
        self.data = {}
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_cursor_escaping_and_empty_page(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return {
                "_embedded": {
                    "records": [{"paging_token": "a&b"}] if len(calls) == 1 else []
                }
            }

        result = report.fetch_pages(3, fetch)
        self.assertEqual(len(report.records(result)), 1)
        self.assertEqual(calls, [report.URL, report.URL + "&cursor=a%26b"])

    def test_stalled_cursor(self):
        with self.assertRaisesRegex(ValueError, "stalled"):
            report.fetch_pages(
                3, lambda url: {"_embedded": {"records": [{"paging_token": "a"}]}}
            )

    def test_offline_pagination_rejected(self):
        self.assertEqual(self.cli("--pages", "2").returncode, 2)

    def test_duplicate_and_conflicting_identity(self):
        row = self.rows[0]
        row["hash"] = "same"
        expected = report.analyze(self.data)
        self.rows.append(row.copy())
        self.assertEqual(report.analyze(self.data), expected)
        self.rows[-1]["other"] = True
        with self.assertRaisesRegex(ValueError, "conflicting"):
            report.analyze(self.data)

    def test_sponsored_source_breakdown(self):
        data = json.loads(Path("source-breakdown.json").read_text())
        self.data = data

        default = report.analyze(data)
        self.assertNotIn("source_accounts", default["P"])

        result = self.cli("--source-breakdown")
        self.assertEqual(result.returncode, 0, result.stderr)
        accounts = json.loads(result.stdout)
        self.assertEqual(
            accounts["P"],
            {
                "failed": 5,
                "source_accounts": {
                    "C1": {"failed": 3, "sponsored": 13, "successful": 10},
                    "C2": {"failed": 2, "sponsored": 9, "successful": 7},
                },
                "sponsored": 22,
                "total": 22,
            },
        )
        self.assertEqual(
            accounts["P"]["sponsored"],
            sum(
                source["sponsored"]
                for source in accounts["P"]["source_accounts"].values()
            ),
        )
        self.assertEqual(
            accounts["P"]["sponsored"],
            sum(
                source["successful"] + source["failed"]
                for source in accounts["P"]["source_accounts"].values()
            ),
        )
        self.assertEqual(accounts["C1"]["total"], 11)
        self.assertEqual(accounts["C1"]["sponsored"], 0)
        self.assertEqual(accounts["C1"]["source_accounts"], {})

    def test_budget_threshold(self):
        self.assertEqual(self.cli("--budget", "200").returncode, 0)
        result = self.cli("--budget", "199")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["remaining"], -1)

    def test_payer_budgets_report_breaches_and_zero_spend(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "budgets.json"
            path.write_text(Path("payer-budgets.json").read_text())
            result = self.cli("--payer-budgets", str(path))
            self.assertEqual(result.returncode, 2)
            budgets = json.loads(result.stdout)["payer_budgets"]
            self.assertEqual(
                budgets,
                {
                    "A": {"limit": 199, "charged": 200, "remaining": -1},
                    "B": {"limit": 50, "charged": 0, "remaining": 50},
                },
            )

            path.write_text('{"A": 200, "B": 50}')
            result = self.cli("--payer-budgets", str(path))
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_payer_budgets_with_top_use_deduplicated_payer_totals(self):
        self.data = json.loads(Path("source-breakdown.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "budgets.json"
            path.write_text('{"P": 22, "NoTx": 50}')
            result = self.cli("--payer-budgets", str(path), "--top", "1")

        self.assertEqual(result.returncode, 0, result.stderr)
        report_data = json.loads(result.stdout)
        self.assertEqual(report_data["accounts"]["P"]["total"], 22)
        self.assertEqual(report_data["accounts"]["P"]["sponsored"], 22)
        self.assertEqual(report_data["accounts"]["P"]["failed"], 5)
        self.assertEqual(report_data["accounts"]["C1"]["total"], 11)
        self.assertEqual(report_data["payer_budgets"]["NoTx"]["remaining"], 50)
        self.assertEqual(report_data["concentration"]["leaders"][0]["charged"], 22)
        self.assertEqual(report_data["concentration"]["other_charged"], 11)

    def test_invalid_payer_budget_values(self):
        invalid_budgets = (
            [],
            {"": 0},
            {"   ": 0},
            {"A": True},
            {"A": -1},
            {"A": 1.5},
            {"A": "1"},
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "budgets.json"
            for value in invalid_budgets:
                path.write_text(json.dumps(value))
                with self.subTest(value=value), self.assertRaises(ValueError):
                    report.load_payer_budgets(path)

    def test_invalid_fee(self):
        for value in (-1, True, 1.5):
            self.rows[0]["fee_charged"] = value
            with self.assertRaises(ValueError):
                report.analyze(self.data)

    def test_live_failed_inclusion(self):
        self.assertIn("include_failed=true", report.URL)
