import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READY = ROOT / "examples" / "ready.srt"
BANDUNG = ROOT / "examples" / "bandung.srt"


class TestBatch(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run(
            [sys.executable, ROOT / "subcek.py", *args],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

    def test_single_report_keeps_its_shape(self):
        result = self.cli("--json", READY)
        self.assertEqual(json.loads(result.stdout), {"cues": 3, "findings": []})
        self.assertEqual(self.cli(READY).stdout, "3 cues checked, 0 findings\n")

    def test_text_distinguishes_files_and_keeps_failure_status(self):
        result = self.cli(BANDUNG, READY)
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"{BANDUNG}:6  OVERLAP", result.stdout)
        self.assertIn(f"{BANDUNG}: 3 cues checked, 2 findings", result.stdout)
        self.assertIn(f"{READY}: 3 cues checked, 0 findings", result.stdout)

    def test_reports_stay_in_input_order(self):
        result = self.cli(READY, "--json", BANDUNG, READY)
        self.assertEqual(result.returncode, 1)
        rows = json.loads(result.stdout)["files"]
        self.assertEqual([row["input"] for row in rows], [1, 2, 3])
        self.assertEqual([len(row["findings"]) for row in rows], [0, 2, 0])
        self.assertNotIn("bandung.srt", result.stdout)
        self.assertNotIn("Hujan", result.stdout)

    def test_options_apply_to_all_inputs(self):
        result = self.cli(READY, READY, "--duration", "6.8", "--json")
        self.assertEqual(result.returncode, 1)
        rows = json.loads(result.stdout)["files"]
        self.assertEqual([row["findings"][0]["code"] for row in rows], ["CLIPPED"] * 2)

    def test_two_clean_inputs(self):
        result = self.cli(READY, READY, "--json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(json.loads(result.stdout)["files"]), 2)

    def test_bad_inputs_leave_other_reports_available(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            bad = folder / "private.srt"
            bad.write_bytes(b"\x80\x80")
            missing = folder / "missing.srt"
            result = self.cli("--json", missing, BANDUNG, folder, bad, READY)
            self.assertEqual(result.returncode, 2)
            rows = json.loads(result.stdout)["files"]
            self.assertEqual(rows[0], {"input": 1, "error": "read"})
            self.assertEqual(len(rows[1]["findings"]), 2)
            self.assertEqual(rows[2], {"input": 3, "error": "read"})
            self.assertEqual(rows[3], {"input": 4, "error": "encoding"})
            self.assertEqual(rows[4], {"input": 5, "cues": 3, "findings": []})
            self.assertNotIn(directory, result.stdout + result.stderr)
            self.assertNotIn("private.srt", result.stdout + result.stderr)

    def test_text_error_has_path_and_check_continues(self):
        result = self.cli(BANDUNG, ROOT, READY)
        self.assertEqual(result.returncode, 2)
        self.assertIn(str(ROOT), result.stderr)
        self.assertIn(f"{READY}: 3 cues checked", result.stdout)
