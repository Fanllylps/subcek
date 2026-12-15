import codecs
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import subcek

ROOT = Path(__file__).resolve().parents[1]
VTT = (ROOT / "examples/station.vtt").read_text(encoding="utf-8")


class TestWebVTT(unittest.TestCase):
    def test_caption_text_and_times(self):
        cues, problems = subcek.parse(VTT)
        self.assertFalse(problems)
        self.assertEqual(
            cues,
            [
                subcek.Cue(1, 14, 1250, 3000, ("Hujan & kabut.", "Lagi.")),
                subcek.Cue(2, 18, 3000, 4500, ("Sudah reda.",)),
            ],
        )

    def test_cli_header_detection_and_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.txt"
            source = codecs.BOM_UTF8 + VTT.replace("\n", "\r\n").encode()
            path.write_bytes(source)
            result = subprocess.run(
                [sys.executable, ROOT / "subcek.py", path, "--json", "--duration", "4.4"],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["cues"], 2)
            self.assertEqual([(i["code"], i["line"]) for i in data["findings"]], [("CLIPPED", 18)])
            self.assertNotIn("platform", result.stdout)
            self.assertNotIn("Hujan", result.stdout)
            self.assertEqual(path.read_bytes(), source)

    def test_bad_timestamp_does_not_hide_next_block(self):
        for stamp in ("01:00,000", "0:01.200", "00:60.000", "00:00.00", "00:60:01.000"):
            with self.subTest(stamp=stamp):
                source = f"WEBVTT\n\nkey\n{stamp} --> 02:00.000\nA\n\n02:00.000 --> 02:01.000\nB"
                cues, problems = subcek.parse(source)
                self.assertEqual([(f.code, f.line) for f in problems], [("TIME", 4)])
                self.assertEqual([c.text for c in cues], [("B",)])

    def test_missing_blank_lines_keep_cues(self):
        cues, problems = subcek.parse(
            "WEBVTT\n00:00.000 --> 00:01.000\nA\n00:01.000 --> 00:02.000\nB"
        )
        self.assertEqual([(f.code, f.line) for f in problems], [("GAP", 2), ("GAP", 4)])
        self.assertEqual([c.text for c in cues], [("A",), ("B",)])

    def test_visible_width_and_overlap(self):
        source = (
            "WEBVTT\n\n00:00.000 --> 00:02.000\n<c.hi>A&amp;B</c>\n\n"
            "next\n00:01.500 --> 00:02.500\n&lt;x&gt;"
        )
        cues, problems = subcek.parse(source)
        self.assertFalse(problems)
        issues = subcek.inspect(cues, 3, 3)
        self.assertEqual([(i.code, i.line) for i in issues], [("OVERLAP", 7)])
        self.assertIn("500 ms", issues[0].message)

    def test_no_captions(self):
        cues, problems = subcek.parse("\ufeffWEBVTT\n\nNOTE\nempty")
        self.assertFalse(cues)
        self.assertEqual([f.code for f in problems], ["EMPTY"])

    def test_empty_cue_after_markup(self):
        cues, problems = subcek.parse("WEBVTT\n\n00:00.000 --> 00:02.000\n<v Sri></v>")
        self.assertFalse(problems)
        self.assertEqual([f.code for f in subcek.inspect(cues, 12, 32)], ["TEXT"])

    def test_recover_after_broken_timestamp_without_separator(self):
        for prefix in ("", "station\n", "station\nbad timing\n"):
            with self.subTest(prefix=prefix):
                lines = "WEBVTT\n\n" + prefix + "00:00.000 --> bad\nUnusable\n"
                source = lines + "next\n00:03.000 --> 00:05.000 align:start\nValid"
                cues, problems = subcek.parse(source)
                self.assertEqual([f.code for f in problems], ["TIME", "GAP"])
                self.assertEqual(problems[-1].line, len(lines.splitlines()) + 2)
                self.assertEqual(cues, [subcek.Cue(1, problems[-1].line, 3000, 5000, ("Valid",))])
                issues = subcek.inspect(cues, 20, 42, duration_us=4_000_000)
                self.assertEqual([f.code for f in issues], ["CLIPPED"])

    def test_broken_timestamp_immediately_before_next_timing(self):
        source = "WEBVTT\n\n00:00,000 --> 00:01,000\n00:01.000 --> 00:03.000\nGood"
        cues, problems = subcek.parse(source)
        self.assertEqual([(f.code, f.line) for f in problems], [("TIME", 3), ("GAP", 4)])
        self.assertEqual(cues[0].text, ("Good",))

    def test_recovery_ignores_timing_fragments_in_prose(self):
        source = "WEBVTT\n\nbad --> time\ntry 00:00.000 --> 00:01.000\nno timing"
        cues, problems = subcek.parse(source)
        self.assertFalse(cues)
        self.assertEqual([f.code for f in problems], ["TIME"])
