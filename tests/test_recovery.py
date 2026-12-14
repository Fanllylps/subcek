import unittest

from subcek import inspect, parse

FIRST = "00:00:00,000 --> 00:00:02,000"
SECOND = "00:00:01,750 --> 00:00:03,000"


class TestRecovery(unittest.TestCase):
    def test_missing_number_does_not_hide_an_overlap(self):
        cues, errors = parse(f"1\n{FIRST}\nHi\n\n{SECOND}\nBye")
        self.assertEqual([(e.line, e.code) for e in errors], [(5, "INDEX")])
        self.assertEqual([c.line for c in cues], [2, 5])
        self.assertEqual(inspect(cues, 20, 42)[0].message, "250 ms with cue 1 (line 2).")

    def test_broken_time_followed_by_a_valid_cue_without_blank(self):
        cues, errors = parse(f"1\nbad time\ntext\n2\n{SECOND}\nBye")
        self.assertEqual([(e.line, e.code) for e in errors], [(2, "TIME")])
        self.assertEqual([(c.number, c.line) for c in cues], [(2, 5)])

    def test_adjacent_unnumbered_cues_keep_text_separate(self):
        cues, errors = parse(f"{FIRST}\nHi\n{SECOND}\nBye")
        self.assertEqual([e.line for e in errors], [1, 3])
        self.assertEqual([c.text for c in cues], [("Hi",), ("Bye",)])

    def test_garbage_does_not_swallow_next_header(self):
        cues, errors = parse(f"bad\nignored\n17\n{FIRST}\n42")
        self.assertEqual([e.code for e in errors], ["INDEX"])
        self.assertEqual((cues[0].number, cues[0].text), (17, ("42",)))

    def test_adjacent_numbers_do_not_consume_next_index(self):
        cues, errors = parse(f"1\n2\n{FIRST}\nHi")
        self.assertEqual([e.code for e in errors], ["TIME"])
        self.assertEqual(cues[0].number, 2)
