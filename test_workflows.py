import json
import subprocess
import sys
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

    def test_invalid_fee(self):
        for value in (-1, True, 1.5):
            self.rows[0]["fee_charged"] = value
            with self.assertRaises(ValueError):
                report.analyze(self.data)

    def test_live_failed_inclusion(self):
        self.assertIn("include_failed=true", report.URL)
