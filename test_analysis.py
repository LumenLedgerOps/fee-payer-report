import json
import subprocess
import sys
import unittest
from pathlib import Path

import stellar_fee_payer_report as app


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("example.json").read_text())

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "report.py", *args],
            input=json.dumps(self.data),
            text=True,
            capture_output=True,
            check=False,
        )

    def test_ties(self):
        result = app.concentration(
            {"Z": {"total": 2}, "B": {"total": 2}, "A": {"total": 2}}, 1
        )
        self.assertEqual(result["leaders"][0]["payer"], "A")
        self.assertEqual(result["share_bps"], 3333)
        self.assertEqual(result["other_charged"], 4)

    def test_no_volume(self):
        self.assertIsNone(app.concentration({}, 5)["share_bps"])

    def test_budget(self):
        result = self.cli("--top", "5", "--budget", "199")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["concentration"]["top_charged"], 200)

    def test_zero_count(self):
        self.assertEqual(self.cli("--top", "0").returncode, 2)
