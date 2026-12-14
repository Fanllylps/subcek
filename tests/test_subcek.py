import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import subcek

ROOT = Path(__file__).resolve().parents[1]
STAMP = "00:00:00,000 --> 00:00:01,000"


def check(text, cps=20, width=42):
    cues, problems = subcek.parse(text)
    return problems + subcek.inspect(cues, cps, width)


def codes(text, **kwargs):
    return [f.code for f in check(text, **kwargs)]


class TestSubtitles(unittest.TestCase):
    def test_empty_file(self):
        self.assertEqual(codes("  \n\n"), ["EMPTY"])

    def test_bom_crlf_and_multiline(self):
        self.assertFalse(check(f"\ufeff1\r\n{STAMP}\r\nPagi,\r\nBandung!"))

    def test_bad_blocks_recover_at_next_blank_line(self):
        cues, problems = subcek.parse(f"no index\n\n2\ninvalid\n\n3\n{STAMP}\nok")
        self.assertEqual([(f.code, f.line) for f in problems], [("INDEX", 1), ("TIME", 4)])
        self.assertEqual([c.number for c in cues], [3])

    def test_invalid_timestamp(self):
        for stamp in ("00:60:00,000", "00:00:61,000", "00:00:00.000", "00:00:00,00"):
            with self.subTest(stamp=stamp):
                self.assertEqual(codes(f"1\n{stamp} --> 00:01:00,000\nHello"), ["TIME"])

    def test_zero_or_negative_duration(self):
        for start in ("01", "02"):
            self.assertEqual(codes(f"1\n00:00:{start},000 --> 00:00:01,000\nx"), ["DURATION"])

    def test_no_text(self):
        self.assertEqual(codes(f"1\n{STAMP}\n<i></i>"), ["TEXT"])

    def test_missing_separator(self):
        cues, problems = subcek.parse(f"1\n{STAMP}\none\n2\n{STAMP}\ntwo")
        self.assertEqual(len(cues), 2)
        self.assertEqual([(i.code, i.line) for i in problems], [("GAP", 4)])

    def test_number_in_text(self):
        self.assertFalse(check(f"1\n{STAMP}\n2026\nBandung"))

    def test_missing_index_between_cues(self):
        self.assertIn("INDEX", codes(f"1\n{STAMP}\nHi\n{STAMP}\nHello"))

    def test_touching_boundaries_are_ok(self):
        self.assertFalse(check(f"1\n{STAMP}\nA\n\n2\n00:00:01,000 --> 00:00:02,000\nB"))

    def test_contained_intervals(self):
        findings = check(
            "1\n00:00:00,000 --> 00:00:10,000\nA\n\n"
            "2\n00:00:01,000 --> 00:00:02,000\nB\n\n"
            "3\n00:00:09,999 --> 00:00:12,000\nC"
        )
        self.assertEqual(
            [f.message for f in findings],
            ["1000 ms with cue 1 (line 2).", "1 ms with cue 1 (line 2)."],
        )

    def test_out_of_order(self):
        self.assertEqual(codes(f"1\n00:00:03,000 --> 00:00:04,000\nA\n\n2\n{STAMP}\nB"), ["ORDER"])

    def test_limits_ignore_basic_markup(self):
        text = f'1\n{STAMP}\n<font color="red">Café</font>\n<i>海</i>'
        self.assertFalse(check(text, cps=6, width=4))
        self.assertEqual(codes(text, cps=5, width=3), ["WIDTH", "SPEED"])

    def test_large_numeric_input(self):
        self.assertEqual(codes("9" * 5000 + "\n"), ["INDEX"])


class TestCommand(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run(
            [sys.executable, ROOT / "subcek.py", *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )

    def test_ready_sample(self):
        p = self.cli(ROOT / "examples/ready.srt")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("3 cues checked, 0 findings", p.stdout)

    def test_json_and_exit_code(self):
        p = self.cli("--json", ROOT / "examples/bandung.srt")
        self.assertEqual(p.returncode, 1)
        data = json.loads(p.stdout)
        self.assertEqual(data["cues"], 3)
        self.assertEqual(
            [(i["code"], i["line"]) for i in data["findings"]], [("OVERLAP", 6), ("SPEED", 11)]
        )
        self.assertNotIn("Hujan", p.stdout)
        self.assertNotIn("bandung.srt", p.stdout)

    def test_preserves_original_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "my captions.srt"
            original = f"\ufeff1\r\n{STAMP}\r\nÉté".encode()
            path.write_bytes(original)
            self.assertEqual(self.cli(path).returncode, 0)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_io_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.srt"
            for target in (path, path.parent):
                self.assertEqual(self.cli(target).returncode, 2)
            path.write_bytes(b"\xff\xfe\x80")
            result = self.cli(path)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_reject_non_positive_thresholds(self):
        for flag in ("--max-cps", "--max-width"):
            self.assertEqual(self.cli(flag, "0", ROOT / "examples/ready.srt").returncode, 2)
