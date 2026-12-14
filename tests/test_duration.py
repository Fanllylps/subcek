"""Regression checks for caption timing after a video is trimmed."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

import subcek

ROOT = Path(__file__).resolve().parents[1]


class TestDuration(unittest.TestCase):
    def run_checker(self, duration, example="ready.srt"):
        return subprocess.run(
            [
                sys.executable,
                ROOT / "subcek.py",
                ROOT / "examples" / example,
                "--duration",
                duration,
                "--json",
            ],
            text=True,
            capture_output=True,
            check=False,
            timeout=5,
        )

    def test_documented_command(self):
        result = subprocess.run(
            [sys.executable, "subcek.py", "examples/ready.srt", "--duration", "6,8"],
            cwd=ROOT,
            check=False,
            text=True,
            capture_output=True,
            timeout=5,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("CLIPPED  Ends 200 ms past the video.", result.stdout)
        self.assertIn("3 cues checked, 1 finding\n", result.stdout)

    def test_partly_clipped(self):
        result = self.run_checker("6.800000")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "cues": 3,
                "findings": [
                    {"line": 11, "code": "CLIPPED", "message": "Ends 200 ms past the video."}
                ],
            },
        )

    def test_exact_end_and_longer_video(self):
        for value in ("7", "00:00:07,000", "00:00:07.001", "01:00:00"):
            with self.subTest(value=value):
                result = self.run_checker(value)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_cut_at_start_of_last_cue(self):
        result = self.run_checker("4.6")
        self.assertEqual(result.returncode, 1)
        self.assertEqual([f["code"] for f in json.loads(result.stdout)["findings"]], ["OUTSIDE"])

    def test_all_cues_checked_even_during_an_overlap(self):
        result = self.run_checker("1.9", "bandung.srt")
        findings = json.loads(result.stdout)["findings"]
        self.assertEqual([f["line"] for f in findings], sorted(f["line"] for f in findings))
        self.assertCountEqual(
            [f["code"] for f in findings], ["CLIPPED", "CLIPPED", "OUTSIDE", "OVERLAP", "SPEED"]
        )
        self.assertNotIn("Bandung", result.stdout)
        self.assertNotIn("bandung.srt", result.stdout)

    def test_submillisecond_fraction_does_not_round_up(self):
        result = self.run_checker("6.999999")
        self.assertEqual(result.returncode, 1)
        issue = json.loads(result.stdout)["findings"][0]
        self.assertEqual(issue["code"], "CLIPPED")
        self.assertIn("0.001 ms", issue["message"])

    def test_invalid_duration_is_a_usage_error(self):
        for value in (
            "0",
            "00:00:00,000",
            "-1",
            "60:00",
            "00:60:00",
            "00:00:60",
            "NaN",
            "0.000001",
            "1e3",
            "6.8s",
            "inf",
            "6.0000001",
        ):
            with self.subTest(value=value):
                result = self.run_checker(value)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--duration", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(result.stdout)

    def test_invalid_cue_does_not_get_redundant_end_warning(self):
        cues, _ = subcek.parse("1\n00:00:02,000 --> 00:00:01,000\nHello")
        problems = subcek.inspect(cues, 20, 42, duration_us=500_000)
        self.assertEqual([f.code for f in problems], ["DURATION"])
