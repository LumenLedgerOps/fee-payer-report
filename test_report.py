import json
import unittest
from pathlib import Path

from report import analyze


class ReportTest(unittest.TestCase):
    def test_example(self):
        data = json.loads(Path("example.json").read_text())
        self.assertEqual(
            analyze(data), {"A": {"total": 200, "sponsored": 100, "failed": 100}}
        )

    def test_missing_fields(self):
        with self.assertRaises(KeyError):
            analyze({})
