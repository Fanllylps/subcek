# subcek

Check SRT and WebVTT files for overlapping subtitles and rushed lines before you export a video. One Python file, no dependencies. Your subtitles stay on your computer.

[Petunjuk Bahasa Indonesia](README.id.md) · [Example with issues](examples/bandung.srt) · [Retimed example](examples/ready.srt)

## Try it

Use Python 3.11 or newer. On Windows, replace `python` with `py` if needed.

```sh
git clone https://github.com/Fanllylps/subcek.git
cd subcek
python subcek.py examples/bandung.srt
```

```text
examples/bandung.srt:6  OVERLAP  200 ms with cue 1 (line 2).
examples/bandung.srt:11  SPEED  36.0 chars/s (limit 20).
3 cues checked, 2 findings
```

Cue 2 starts before cue 1 ends. The final sentence has 36 characters and just one second on screen. In the [retimed file](examples/ready.srt), cue 2 starts at 2 seconds and the last sentence gets 2.4 seconds.

```sh
python subcek.py examples/ready.srt
# 3 cues checked, 0 findings
```

## Install the command

To run the checker from any directory, install it from a local checkout in a virtual environment.

```sh
python -m pip install .
subcek --help
```

If you use pipx, run `pipx install .` in the checkout instead. Both commands install the local code. You can also keep running `python subcek.py` without installing anything.

## Check your own captions

```sh
python subcek.py "my video.srt" --max-cps 17 --max-width 36
python subcek.py "my video.srt" --json
```

The defaults are 20 characters per second and 42 characters per line. Adjust both for your audience. The checker reports issues without rewriting files. It reads no video or audio.

| Code | What to check |
| --- | --- |
| `CLIPPED`, `OUTSIDE` | With `--duration`, a cue runs past the end or starts when the video is already over. |
| `OVERLAP` | Two cues share time. Adjacent cues may meet at the same millisecond. |
| `SPEED`, `WIDTH` | Reading speed or line length exceeds your limit. |
| `ORDER`, `DURATION` | Start times go backwards, or a cue has no positive duration. |
| `EMPTY`, `INDEX`, `TIME`, `GAP`, `TEXT` | Empty input, missing number, invalid timing, missing separator or empty cue. |

For SubRip, use UTF-8 with numeric indices, comma milliseconds and a blank line between cues. An initial BOM and Windows line endings are fine. Extra timestamp positioning fields are outside this format. After a damaged block, checks resume at the next recognizable cue. A missing number still raises `INDEX`, but the checker uses the cue’s position as a temporary number so you can see timing problems in the same run.

The checker counts Unicode code points, ignores basic formatting tags (`b`, `i`, `u`, `s`, `font`) and joins lines with a space for reading speed. It does not measure pixel width. An overlap points to one earlier cue with the furthest end time. Simultaneous speakers can overlap intentionally.

## Check the final cut

After a trim, the captions may outlast the video. The sample ends at 7 seconds. Try it against a 6.8-second cut.

```sh
python subcek.py examples/ready.srt --duration 6.8
```

```text
examples/ready.srt:11  CLIPPED  Ends 200 ms past the video.
3 cues checked, 1 finding
```

Enter the exported duration in seconds or as a timecode like `00:00:06,800`. Both forms accept a decimal point or comma and up to six fractional digits. The minimum duration is 1 ms. A cue may end exactly at the cut. A cue that starts there has no time to appear and gets `OUTSIDE`.

This check is optional. Reading speed still uses the original cue duration. No video file is needed.

## Check a WebVTT export

Run `python subcek.py examples/station.vtt` on a UTF-8 file starting with `WEBVTT`. Use a blank line after the header and between cues. Times use a decimal point, as in `00:01.250 --> 00:03.000`. Hours are optional.

Cue identifiers and positioning settings are optional. Reports use cue order and source line numbers. The checker skips `NOTE`, `STYLE` and `REGION` blocks and strips common cue tags before counting characters. It doesn't validate styling or placement.

After a broken WebVTT timestamp, checks resume at the next complete timing line even if the blank separator is missing.

## Check several files

Pass the files in the order you want to review them. The same limits apply to every file. The checker skips directories and reports them as input errors.

```sh
python subcek.py examples/ready.srt examples/bandung.srt --json
```

With multiple files, `--json` returns a `files` array. Each entry has an `input` number starting at 1, so you can match results to files without including paths in the report. Unreadable files get `"error": "read"` or `"error": "encoding"`. The remaining files are still checked. Any input error gives exit code 2, even if another file has findings.

## Read from an editor or pipe

Use a single dash for standard input. For example, in a POSIX shell you can redirect a file into the checker.

    python subcek.py - --json < examples/ready.srt

You can mix one stream with other files. Both accept UTF-8 and UTF-16 with a byte order mark (BOM). For older SRT exports in a local code page, save a UTF-8 copy first.

## Check a translation against the original

```sh
python subcek.py translated.srt --reference original.srt --tolerance-ms 40
```

This pairs cues in file order and ignores differences in numbering and wording. By default, both times must match exactly. Here, either boundary can move by up to 40 ms. A `SYNC` finding such as `Start +80 ms, end -30 ms` means the translation starts 80 ms later and ends 30 ms earlier.

If a cue was split or merged, `COUNT` reports the different totals and skips the timing comparison. Other checks still run on the translation. A malformed reference timeline exits with code 2.

If every start and end is exactly 250 ms late, the text report shows one OFFSET and suggests moving the track 250 ms earlier. This requires at least two cues and a shift outside your tolerance. Even a 1 ms difference between shifts keeps individual SYNC findings. JSON always keeps the per-cue results. No files are changed.

## Apply caption limits

    python subcek.py examples/ready.srt --min-duration-ms 800 --min-gap-ms 80 --max-lines 2

These example limits flag cues shown for less than 800 ms (SHORT), pauses under 80 ms (PAUSE) and cues with more than two lines (LINES). The first two cues in the example touch, so the second gets a PAUSE finding. Overlaps still get OVERLAP alone for the gap check. Each option is independent and off by default.

Lines containing only formatting tags do not count toward the line limit or reading speed. Width warnings still point to the original file line.

## Find the fastest cue

    $ python subcek.py examples/ready.srt --stats
    3 cues checked, 0 findings
    Coverage 6900 ms, peak 16.4 chars/s at line 6, longest line 36 chars

The busiest cue starts on timing line 6. Coverage counts time with at least one active cue, so simultaneous speakers share the same milliseconds. Stats use the full subtitle timeline even when you pass `--duration`. Cues with invalid durations are skipped.

With `--json --stats`, each readable input gets a `stats` object with `coverage_ms`, `peak_cps`, `peak_line` and `longest_line_chars`. If there are no positive durations, the two peak fields are null.

## Use in a script

Exit code **0** means no findings, **1** means review the report, and **2** means a usage or input error. With `--json`, standard output contains a cue count and findings with line numbers, codes and messages. It omits filenames and caption text. Error messages go to standard error and may include the path.

```json
{"cues": 3, "findings": []}
```

[Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
