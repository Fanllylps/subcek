"""Compare a translated track to a source timeline without exposing dialogue."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "subcek.py"
SOURCE = "1\n00:00:00,000 --> 00:00:02,000\nHello\n\n2\n00:00:03,000 --> 00:00:05,000\nGoodbye\n"
TRANSLATION = (
    "7\n00:00:00,000 --> 00:00:02,000\nHalo\n\n9\n00:00:03,000 --> 00:00:05,000\nSampai jumpa\n"
)


class TestReference(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.reference = Path(directory.name) / "private source.srt"
        self.translation = Path(directory.name) / "private translation.srt"
        self.reference.write_bytes(SOURCE.encode("utf-8-sig"))
        self.translation.write_text(TRANSLATION, encoding="utf-8")

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, SCRIPT, self.translation, "--json", *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )

    def compare(self, *args):
        return self.cli("--reference", self.reference, *args)

    def test_ignores_text_and_cue_numbers_and_preserves_files(self):
        expected = [p.read_bytes() for p in (self.reference, self.translation)]
        result = self.compare()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"cues": 2, "findings": []})
        self.assertEqual([p.read_bytes() for p in (self.reference, self.translation)], expected)

    def test_tolerance_applies_to_each_boundary(self):
        later = TRANSLATION.replace("03,000", "03,080").replace("05,000", "04,970")
        self.translation.write_text(later, encoding="utf-8")
        for tolerance in ("0", "79"):
            with self.subTest(tolerance=tolerance):
                result = self.compare("--tolerance-ms", tolerance)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(
                    json.loads(result.stdout)["findings"],
                    [
                        {
                            "line": 6,
                            "code": "SYNC",
                            "message": "Reference line 6. Start +80 ms, end -30 ms.",
                        }
                    ],
                )
                self.assertNotIn("private", result.stdout)
                self.assertNotIn("Sampai", result.stdout)
        self.assertEqual(self.compare("--tolerance-ms", "80").returncode, 0)

    def test_end_only_drift_uses_line_numbers_from_each_file(self):
        self.reference.write_text(SOURCE.replace("Hello", "Hello\nthere"), encoding="utf-8")
        self.translation.write_text(TRANSLATION.replace("05,000", "05,001"), encoding="utf-8")
        result = self.compare()
        self.assertEqual(result.returncode, 1)
        (issue,) = json.loads(result.stdout)["findings"]
        self.assertEqual(issue["line"], 6)
        self.assertIn("Reference line 7. Start +0 ms, end +1 ms.", issue["message"])

    def test_missing_first_cue_reports_one_count_error(self):
        self.translation.write_text(TRANSLATION.split("\n\n")[1], encoding="utf-8")
        result = self.compare()
        self.assertEqual(result.returncode, 1)
        (problem,) = json.loads(result.stdout)["findings"]
        self.assertEqual(problem["code"], "COUNT")
        self.assertEqual(problem["line"], 1)

    def test_malformed_target_skips_comparison(self):
        self.translation.write_text(TRANSLATION.replace("02,000", "02,xxx"), encoding="utf-8")
        result = self.compare()
        self.assertEqual(result.returncode, 1)
        self.assertEqual([f["code"] for f in json.loads(result.stdout)["findings"]], ["TIME"])

    def test_local_checks_still_apply(self):
        result = self.compare("--duration", "4.8", "--max-width", "8")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            [f["code"] for f in json.loads(result.stdout)["findings"]], ["CLIPPED", "WIDTH"]
        )

    def test_invalid_tolerance(self):
        for args in [
            ("--tolerance-ms", "0"),
            ("--reference", self.reference, "--tolerance-ms", "-1"),
        ]:
            with self.subTest(args=args):
                p = self.cli(*args)
                self.assertEqual(p.returncode, 2)
                self.assertIn("--tolerance-ms", p.stderr)

    def test_bad_reference(self):
        for sample in (
            "",
            "1\nmalformed\nprivate phrase",
            SOURCE.replace("02,000", "00,000"),
            "\n\n".join(reversed(SOURCE.split("\n\n"))),
        ):
            with self.subTest(sample=sample):
                self.reference.write_text(sample, encoding="utf-8")
                p = self.compare()
                self.assertEqual(p.returncode, 2)
                self.assertIn("reference", p.stderr)
                self.assertNotIn("private phrase", p.stderr)
                self.assertFalse(p.stdout)

    def test_unreadable_reference(self):
        self.reference.write_bytes(b"\xff\x80")
        for case in ("bad encoding", "missing file", "directory"):
            with self.subTest(case=case):
                if case == "missing file":
                    self.reference.unlink()
                elif case == "directory":
                    self.reference.mkdir()
                p = self.compare()
                self.assertEqual(p.returncode, 2)
                self.assertNotIn("Traceback", p.stderr)
                self.assertFalse(p.stdout)

    def test_one_vtt_reference_for_two_srt_inputs(self):
        self.reference.write_text(
            "WEBVTT\n\n00:00.000 --> 00:02.000\nOne\n\n00:03.000 --> 00:05.000\nTwo\n",
            encoding="utf-8",
        )
        result = self.compare(self.translation)
        self.assertEqual(result.returncode, 0)
        files = json.loads(result.stdout)["files"]
        self.assertEqual([item["findings"] for item in files], [[], []])

    def test_reference_requires_a_file(self):
        result = self.cli("--reference", "-")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--reference", result.stderr)
