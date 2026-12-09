import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import review

ROOT = Path(__file__).resolve().parent


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        self.demo = json.loads((ROOT / "demo.json").read_text())
        self.single = copy.deepcopy(self.demo)
        self.single["receipts"] = self.single["receipts"][:1]
        self.row = self.single["receipts"][0]

    def result(self):
        return review.inspect(self.single)["receipts"][0]

    def run_cli(self, payload):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_bytes(payload)
            return subprocess.run([sys.executable, str(ROOT / "review.py"), str(path)],
                                  capture_output=True, text=True, check=False, timeout=5)

    def test_demo_summary(self):
        self.assertEqual(review.inspect(self.demo)["summary"], dict(MATCH=1, REVIEW=1, BLOCK=1))

    def test_exact_match_and_field_order(self):
        self.row["contract"] = dict(reversed(tuple(self.row["contract"].items())))
        self.assertEqual(self.result(), dict(id="current-copies", status="MATCH", reasons=[]))

    def test_missing_current_field_blocks(self):
        del self.row["contract"]["quantity"]
        self.assertEqual(self.result()["reasons"],
                         [dict(level="BLOCK", code="REQUIRED_FIELD_MISSING", field="quantity")])

    def test_extra_recorded_field_reviews(self):
        self.row["contract"]["shelf"] = dict(kind="text", unit="none")
        self.assertEqual(self.result()["status"], "REVIEW")
        self.assertEqual(self.result()["reasons"][0]["code"], "RECORDED_FIELD_NOT_EXPECTED")

    def test_combined_kind_unit_and_evidence_findings(self):
        self.row["contract"]["quantity"] = dict(kind="text", unit="cases")
        self.row["evidence_revision"] = None
        assessment = self.result()
        self.assertEqual(assessment["status"], "BLOCK")
        self.assertEqual([r["code"] for r in assessment["reasons"]],
                         ["FIELD_KIND_CHANGED", "FIELD_UNIT_CHANGED", "EVIDENCE_REVISION_MISSING"])

    def test_evidence_revision_is_case_sensitive(self):
        self.row["evidence_revision"] = self.row["evidence_revision"].upper()
        self.assertEqual(self.result()["status"], "REVIEW")

    def test_recipe_mismatch_blocks(self):
        self.row["recipe"] = "fictional-store-catalog"
        self.assertEqual(self.result()["reasons"], [dict(level="BLOCK", code="RECIPE_MISMATCH")])

    def test_duplicate_receipts_rejected(self):
        self.single["receipts"].append(copy.deepcopy(self.row))
        with self.assertRaisesRegex(ValueError, "duplicate receipt"):
            self.result()

    def test_unmodeled_fields_rejected(self):
        self.row["notes"] = False
        with self.assertRaisesRegex(ValueError, "invalid receipt"):
            self.result()

    def test_non_string_kind_rejected(self):
        self.row["contract"]["quantity"]["kind"] = []
        with self.assertRaisesRegex(ValueError, "invalid receipt contract kind"):
            self.result()

    def test_cli_success_exit_and_json(self):
        result = self.run_cli(json.dumps(self.single).encode())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["summary"], dict(MATCH=1, REVIEW=0, BLOCK=0))

    def test_cli_demo_exit_and_json(self):
        result = self.run_cli((ROOT / "demo.json").read_bytes())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["summary"], dict(MATCH=1, REVIEW=1, BLOCK=1))

    def test_cli_duplicate_key_no_partial_report(self):
        result = self.run_cli(b'{"current":{},"current":{},"receipts":[]}')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("duplicate JSON key", result.stderr)

    def test_cli_oversize_utf8_and_malformed(self):
        for payload in (b" " * (review.MAX_BYTES + 1), b"\xff", b"{", b"[" * 1000):
            with self.subTest(payload=payload[:5]):
                result = self.run_cli(payload)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
