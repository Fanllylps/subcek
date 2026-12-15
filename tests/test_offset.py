import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "subcek.py"


def track(offset, count=3):
    blocks = []
    for i in range(count):
        start = (2 * i + 1) * 1000 + offset
        end = start + 1000
        blocks.append(
            f"{i + 1}\n00:00:{start // 1000:02},{start % 1000:03} --> "
            f"00:00:{end // 1000:02},{end % 1000:03}\nHalo"
        )
    return "\n\n".join(blocks)


class TestTrackOffset(unittest.TestCase):
    def cli(self, source, *args, count=3):
        with tempfile.TemporaryDirectory() as folder:
            reference = Path(folder) / "original.srt"
            reference.write_text(track(0, count), encoding="utf-8")
            return subprocess.run(
                [sys.executable, SCRIPT, "-", "--reference", reference, *args],
                input=source,
                text=True,
                capture_output=True,
                check=False,
                timeout=5,
            )

    def test_late_track_has_one_correction(self):
        result = self.cli(track(250))
        self.assertEqual(result.returncode, 1)
        self.assertIn("OFFSET  All 3 cues are 250 ms late. Shift 250 ms earlier", result.stdout)
        self.assertIn("1 finding", result.stdout)
        self.assertNotIn("SYNC", result.stdout)

    def test_early_track_retains_unrelated_findings(self):
        result = self.cli(track(-120), "--duration", "5")
        self.assertIn("120 ms early. Shift 120 ms later", result.stdout)
        self.assertIn("CLIPPED", result.stdout)
        self.assertIn("2 findings", result.stdout)

    def test_change_to_one_end_keeps_individual_diagnostics(self):
        result = self.cli(track(250).replace("06,250", "06,249"), "--tolerance-ms", "20")
        self.assertNotIn("OFFSET", result.stdout)
        self.assertEqual(result.stdout.count("SYNC"), 3)
        self.assertIn("end +249 ms", result.stdout)

    def test_tolerance_is_inclusive(self):
        self.assertEqual(self.cli(track(250), "--tolerance-ms", "250").returncode, 0)
        self.assertIn("OFFSET", self.cli(track(250), "--tolerance-ms", "249").stdout)

    def test_json_keeps_line_level_findings(self):
        result = self.cli(track(-120), "--json")
        rows = json.loads(result.stdout)["findings"]
        self.assertEqual(
            [(row["line"], row["code"]) for row in rows], [(2, "SYNC"), (6, "SYNC"), (10, "SYNC")]
        )

    def test_single_cue_and_missing_cues(self):
        self.assertIn("SYNC", self.cli(track(10, 1), count=1).stdout)
        self.assertIn("COUNT", self.cli(track(10, 2)).stdout)
