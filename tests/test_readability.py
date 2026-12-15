import unittest

from subcek import inspect, parse, track_stats

SRT = "1\n00:00:00,000 --> 00:00:01,000\n"
VTT = "WEBVTT\n\n00:00.000 --> 00:01.000\n"


class TestReadability(unittest.TestCase):
    def test_tags_do_not_add_spaces_or_lines(self):
        for caption in (SRT + "<i>\nHalo\n</i>", VTT + "<v Ina>\nHalo\n</v>"):
            with self.subTest(caption=caption):
                cues, errors = parse(caption)
                self.assertFalse(errors)
                self.assertEqual(inspect(cues, 4, 4, max_lines=1), [])
                self.assertEqual(track_stats(cues).peak_cps, 4.0)

    def test_width_still_points_at_the_original_line(self):
        cues, _ = parse(SRT + "<i>\nHujan\n</i>\nDi Bandung")
        issues = inspect(cues, 16, 8, max_lines=2)
        self.assertEqual([(item.code, item.line) for item in issues], [("WIDTH", 6)])
        self.assertEqual(track_stats(cues).peak_cps, 16.0)

    def test_empty_markup_still_reports_missing_text(self):
        cues, _ = parse(VTT + "<b>\n</b>\n<i></i>")
        self.assertEqual([f.code for f in inspect(cues, 1, 1, max_lines=1)], ["TEXT"])
        self.assertEqual(track_stats(cues).peak_cps, 0.0)

    def test_visible_lines_keep_a_word_boundary(self):
        cues, _ = parse(SRT + "Halo\nBandung")
        self.assertEqual([f.code for f in inspect(cues, 11, 8, max_lines=1)], ["LINES", "SPEED"])
        self.assertEqual(track_stats(cues).peak_cps, 12.0)
