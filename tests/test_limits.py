import json
import subprocess
import sys
import unittest
from pathlib import Path

from subcek import Cue, inspect

ROOT = Path(__file__).resolve().parents[1]


def codes(*times, **limits):
    cues = [Cue(i, i * 4 - 2, start, end, ("a",)) for i, (start, end) in enumerate(times, 1)]
    return [item.code for item in inspect(cues, 20, 42, **limits)]


class CaptionLimits(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(codes((0, 800), (900, 1700), min_duration_ms=800, min_gap_ms=100), [])
        self.assertEqual(
            codes((0, 799), (898, 1700), min_duration_ms=800, min_gap_ms=100), ["SHORT", "PAUSE"]
        )

    def test_adjacent_cues(self):
        times = ((0, 500), (500, 1000))
        self.assertEqual(codes(*times), [])
        self.assertEqual(codes(*times, min_gap_ms=1), ["PAUSE"])

    def test_shorter_nested_cue_does_not_reset_gap(self):
        self.assertEqual(
            codes((0, 1000), (100, 300), (1020, 2000), min_gap_ms=40), ["OVERLAP", "PAUSE"]
        )

    def test_invalid_cue_does_not_set_a_gap_or_raise_short(self):
        self.assertEqual(
            codes((0, 1000), (1020, 900), (1200, 2000), min_gap_ms=100, min_duration_ms=500),
            ["DURATION"],
        )

    def test_gaps_follow_playback_order(self):
        self.assertEqual(codes((1010, 2000), (0, 1000), min_gap_ms=20), ["ORDER", "PAUSE"])

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, ROOT / "subcek.py", ROOT / "examples/ready.srt", "--json", *args],
            check=False,
            capture_output=True,
            timeout=5,
        )

    def test_limits_are_independent(self):
        result = self.cli("--max-lines", "1", "--min-gap-ms", "100", "--min-duration-ms", "2100")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            [f["code"] for f in json.loads(result.stdout)["findings"]], ["SHORT", "LINES", "PAUSE"]
        )
        self.assertEqual(self.cli("--max-lines", "2").returncode, 0)

    def test_positive_limits(self):
        for flag in ("--max-lines", "--min-duration-ms", "--min-gap-ms"):
            self.assertEqual(self.cli(flag, "0").returncode, 2)
