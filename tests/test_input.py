import codecs
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUE = "1\r\n00:00:00,000 --> 00:00:02,000\r\nCafé 🚆\r\n"


class EditorInput(unittest.TestCase):
    def cli(self, data, *args):
        return subprocess.run(
            [sys.executable, ROOT / "subcek.py", "--json", *args],
            input=data,
            check=False,
            capture_output=True,
            timeout=5,
        )

    def test_pipe_and_disk_in_one_command(self):
        result = self.cli(CUE.encode(), "-", ROOT / "examples/station.vtt")
        self.assertEqual(result.returncode, 0)
        rows = json.loads(result.stdout)["files"]
        self.assertEqual([row["cues"] for row in rows], [1, 2])

    def test_both_byte_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.srt"
            for encoding in ("utf-16-le", "utf-16-be"):
                data = ("\ufeff" + CUE).encode(encoding)
                path.write_bytes(data)
                result = self.cli(b"", path)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(json.loads(result.stdout), {"cues": 1, "findings": []})
                self.assertEqual(path.read_bytes(), data)

    def test_bad_encoding(self):
        for data in (
            codecs.BOM_UTF16_LE + b"x",
            CUE.encode("utf-32"),
            CUE.encode("utf-16-be"),
            b"\xff",
        ):
            with self.subTest(data=data[:4]):
                result = self.cli(data, "-")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"Traceback", result.stderr)

    def test_stdin_can_only_be_checked_once(self):
        result = self.cli(b"", "-", "-")
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"stdin", result.stderr)

    def test_empty_stream_is_a_finding(self):
        result = self.cli(b"", "-")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["findings"][0]["code"], "EMPTY")
