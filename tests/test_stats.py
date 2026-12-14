import json
import subprocess
import sys
import unittest
from pathlib import Path

from subcek import Cue, TrackStats, track_stats

ROOT = Path(__file__).resolve().parents[1]


class TestStats(unittest.TestCase):
    def test_nested_and_partial_overlaps_in_unordered_file(self):
        cues = [
            Cue(1, 2, 800, 1200, ("abc",)),
            Cue(2, 6, 0, 1000, ("a",)),
            Cue(3, 10, 100, 200, ("aa", "b")),
            Cue(4, 15, 1600, 2600, ("abcd",)),
        ]
        self.assertEqual(track_stats(cues), TrackStats(2200, 40.0, 10, 4))

    def test_no_usable_timestamps(self):
        for cues in ([], [Cue(1, 2, 900, 0, ("invisible",))]):
            stats = track_stats(cues)
            self.assertEqual(stats, TrackStats(0, None, None, 0))
            self.assertIn("n/a", stats.summary())

    def test_empty_text_can_have_valid_timing(self):
        self.assertEqual(track_stats([Cue(1, 2, 500, 600, ())]), TrackStats(100, 0.0, 2, 0))

    def test_peak_is_selected_before_rounding(self):
        cues = [Cue(1, 2, 0, 1000, ("abc",)), Cue(2, 6, 1000, 1999, ("xyz",))]
        self.assertEqual(track_stats(cues).peak_line, 6)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "subcek.py", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )

    def test_report_is_opt_in(self):
        result = self.cli("examples/ready.srt", "--json")
        self.assertNotIn("stats", json.loads(result.stdout))
        result = self.cli("examples/ready.srt", "--stats")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Coverage 6900 ms", result.stdout)
        self.assertIn("line 6", result.stdout)

    def test_batch_has_independent_reports(self):
        result = self.cli(
            "--stats",
            "--json",
            "examples/ready.srt",
            "examples/bandung.srt",
            "examples/missing.srt",
        )
        self.assertEqual(result.returncode, 2)
        first, second, missing = json.loads(result.stdout)["files"]
        self.assertEqual(first["stats"]["coverage_ms"], 6900)
        self.assertEqual(second["stats"]["peak_cps"], 36.0)
        self.assertNotIn("stats", missing)
        self.assertNotIn("Bandung", result.stdout)

    def test_video_duration_does_not_trim_stats(self):
        result = self.cli("examples/ready.srt", "--duration", "6", "--stats", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["stats"]["coverage_ms"], 6900)
