"""Check SubRip and WebVTT timing and readability without modifying the input."""

from __future__ import annotations

import argparse
import codecs
import html
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

INDEX = re.compile(r"[0-9]{1,9}")
CLOCK = r"[0-9]{2,9}:[0-5][0-9]:[0-5][0-9],[0-9]{3}"
TIMING = re.compile(rf"({CLOCK})[ \t]*-->[ \t]*({CLOCK})")
TAG = re.compile(r"</?(?:b|i|u|s|font)(?:\s[^<>]*)?>", re.IGNORECASE)


@dataclass(frozen=True)
class Cue:
    number: int
    line: int
    start: int
    end: int
    text: tuple[str, ...]

    @property
    def visible_lines(self) -> tuple[str, ...]:
        # Retain empty entries in text so WIDTH can point to the original source line.
        return tuple(line for line in self.text if line)


@dataclass(frozen=True)
class Finding:
    line: int
    code: str
    message: str


def milliseconds(clock: str) -> int:
    hours, minutes, seconds, ms = map(int, re.split("[:,]", clock))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + ms


VTT_CLOCK = r"(?:[0-9]{2,9}:)?[0-5][0-9]:[0-5][0-9]\.[0-9]{3}"
VTT_TIMING = re.compile(rf"({VTT_CLOCK})[ \t]+-->[ \t]+({VTT_CLOCK})(?:[ \t]+.*)?")
VTT_TAG = re.compile(rf"<(?:{VTT_CLOCK}|/?(?:b|i|u|c|v|lang|ruby|rt)(?:[. \t][^<>]*)?)>")


def vtt_ms(clock: str) -> int:
    if clock.count(":") == 1:
        clock = "00:" + clock
    return milliseconds(clock.replace(".", ","))


def parse_vtt(source: str) -> tuple[list[Cue], list[Finding]]:
    """Read caption cues, ignoring presentation settings and metadata blocks."""
    cues: list[Cue] = []
    findings: list[Finding] = []
    lines = source.removeprefix("\ufeff").splitlines()
    i = 1
    while i < len(lines) and lines[i].strip():
        if "-->" in lines[i]:
            findings.append(Finding(i + 1, "GAP", "Insert a blank line after the WebVTT header."))
            break
        i += 1

    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if re.match(r"NOTE(?:[ \t]|$)", line) or line in {"STYLE", "REGION"}:
            while i < len(lines) and lines[i].strip():
                i += 1
            continue
        if "-->" not in line and i + 1 < len(lines) and lines[i + 1].strip():
            i += 1  # Optional identifier. Keep the report independent of its contents.
        match = VTT_TIMING.fullmatch(lines[i].strip())
        if not match:
            findings.append(
                Finding(i + 1, "TIME", "Expected WebVTT timing with dot milliseconds.")
            )
            i += 1
            while i < len(lines) and lines[i].strip():
                if VTT_TIMING.fullmatch(lines[i].strip()):
                    findings.append(Finding(i + 1, "GAP", "Insert a blank line before this cue."))
                    break
                i += 1
            continue
        start, end = map(vtt_ms, match.groups())
        i += 1
        first = i
        while i < len(lines) and lines[i].strip():
            if "-->" in lines[i]:
                findings.append(Finding(i + 1, "GAP", "Insert a blank line before this cue."))
                break
            i += 1
        text = tuple(html.unescape(VTT_TAG.sub("", s)).strip() for s in lines[first:i])
        cues.append(Cue(len(cues) + 1, first, start, end, text))
    if not cues and not findings:
        findings.append(Finding(1, "EMPTY", "File contains no subtitles."))
    return cues, findings


def parse(source: str) -> tuple[list[Cue], list[Finding]]:
    if re.match(r"\ufeff?WEBVTT(?:[ \t\r\n]|$)", source):
        return parse_vtt(source)
    cues: list[Cue] = []
    findings: list[Finding] = []
    lines = source.removeprefix("\ufeff").splitlines()

    def numbered_header(i: int) -> bool:
        return (
            i + 1 < len(lines)
            and INDEX.fullmatch(lines[i].strip()) is not None
            and TIMING.fullmatch(lines[i + 1].strip()) is not None
        )

    i = 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        if numbered_header(i):
            number = int(lines[i])
            i += 1
        elif TIMING.fullmatch(lines[i].strip()):
            findings.append(Finding(i + 1, "INDEX", "Timing line without a cue index."))
            number = len(cues) + 1
        else:
            if INDEX.fullmatch(lines[i].strip()):
                findings.append(Finding(i + 2, "TIME", "Expected HH:MM:SS,mmm --> HH:MM:SS,mmm."))
            else:
                findings.append(Finding(i + 1, "INDEX", "Expected a numeric cue index."))
            i += 1
            # Recover a valid header even if the preceding block lost its separator.
            while i < len(lines) and lines[i].strip():
                if numbered_header(i) or TIMING.fullmatch(lines[i].strip()):
                    break
                i += 1
            continue

        timing = TIMING.fullmatch(lines[i].strip())
        assert timing is not None
        start, end = map(milliseconds, timing.groups())
        i += 1
        first = i
        while i < len(lines) and lines[i].strip():
            if numbered_header(i):
                findings.append(Finding(i + 1, "GAP", "Insert a blank line before this cue."))
                break
            if TIMING.fullmatch(lines[i].strip()):
                break
            i += 1
        text = tuple(TAG.sub("", line).strip() for line in lines[first:i])
        cues.append(Cue(number, first, start, end, text))
    if not cues and not findings:
        findings.append(Finding(1, "EMPTY", "File contains no subtitles."))
    return cues, findings


def video_duration(value: str) -> int:
    """Convert seconds or an editor timecode to integer microseconds."""
    match = re.fullmatch(
        r"(?:(?P<h>[0-9]{2,9}):(?P<m>[0-5][0-9]):(?P<s>[0-5][0-9])|(?P<seconds>[0-9]{1,13}))"
        r"(?:[.,](?P<fraction>[0-9]{1,6}))?",
        value,
    )
    if not match:
        raise argparse.ArgumentTypeError("use seconds or HH:MM:SS with up to 6 decimal places")
    if match["seconds"]:
        seconds = int(match["seconds"])
    else:
        seconds = int(match["h"]) * 3600 + int(match["m"]) * 60 + int(match["s"])
    micros = seconds * 1_000_000 + int((match["fraction"] or "").ljust(6, "0"))
    if micros < 1000:
        raise argparse.ArgumentTypeError("duration must be at least 1 ms")
    return micros


def inspect(
    cues: list[Cue],
    max_cps: int,
    max_width: int,
    *,
    duration_us: int | None = None,
    min_duration_ms: int = 0,
    min_gap_ms: int = 0,
    max_lines: int | None = None,
) -> list[Finding]:
    findings = []
    for index, cue in enumerate(cues):
        if index and cue.start < cues[index - 1].start:
            findings.append(Finding(cue.line, "ORDER", "Start time precedes the previous cue."))
        visible = cue.visible_lines
        if not visible:
            findings.append(Finding(cue.line, "TEXT", "Cue has no visible text."))
        if max_lines is not None and len(visible) > max_lines:
            findings.append(
                Finding(cue.line, "LINES", f"{len(visible)} lines (limit {max_lines}).")
            )
        for offset, line in enumerate(cue.text, 1):
            if len(line) > max_width:
                findings.append(
                    Finding(
                        cue.line + offset, "WIDTH", f"{len(line)} characters (limit {max_width})."
                    )
                )
        duration = cue.end - cue.start
        if duration <= 0:
            findings.append(Finding(cue.line, "DURATION", "End must be later than start."))
            continue
        if duration < min_duration_ms:
            findings.append(
                Finding(
                    cue.line, "SHORT", f"Shown for {duration} ms (minimum {min_duration_ms} ms)."
                )
            )
        if duration_us is not None:
            if cue.start * 1000 >= duration_us:
                findings.append(Finding(cue.line, "OUTSIDE", "Starts at or beyond the video end."))
            elif cue.end * 1000 > duration_us:
                overrun = cue.end * 1000 - duration_us
                whole, fraction = divmod(overrun, 1000)
                ms = f"{whole}.{fraction:03d}".rstrip("0").rstrip(".")
                findings.append(Finding(cue.line, "CLIPPED", f"Ends {ms} ms past the video."))
        count = len(" ".join(visible))
        if count * 1000 > max_cps * duration:
            findings.append(
                Finding(
                    cue.line, "SPEED", f"{count * 1000 / duration:.1f} chars/s (limit {max_cps})."
                )
            )

    # Keep the furthest end, since a long cue can contain several shorter cues.
    active = None
    for cue in sorted(cues, key=lambda c: c.start):
        if cue.end <= cue.start:
            continue
        if active and cue.start < active.end:
            overlap = min(active.end, cue.end) - cue.start
            findings.append(
                Finding(
                    cue.line,
                    "OVERLAP",
                    f"{overlap} ms with cue {active.number} (line {active.line}).",
                )
            )
        elif active and cue.start - active.end < min_gap_ms:
            gap = cue.start - active.end
            findings.append(
                Finding(cue.line, "PAUSE", f"Gap of {gap} ms (minimum {min_gap_ms} ms).")
            )
        if not active or cue.end > active.end:
            active = cue
    return findings


@dataclass(frozen=True)
class TrackStats:
    coverage_ms: int
    peak_cps: float | None
    peak_line: int | None
    longest_line_chars: int

    def summary(self) -> str:
        peak = (
            "n/a"
            if self.peak_cps is None
            else f"{self.peak_cps:.1f} chars/s at line {self.peak_line}"
        )
        return f"Coverage {self.coverage_ms} ms, peak {peak}, longest line {self.longest_line_chars} chars"


def track_stats(cues: list[Cue]) -> TrackStats:
    """Measure the union of cue intervals, including any time beyond the cut."""
    coverage = last_end = longest = 0
    peak = peak_line = None
    for cue in sorted(cues, key=lambda c: c.start):
        duration = cue.end - cue.start
        if duration <= 0:
            continue
        coverage += max(0, cue.end - max(last_end, cue.start))
        last_end = max(last_end, cue.end)
        longest = max(longest, max(map(len, cue.text), default=0))
        speed = len(" ".join(cue.visible_lines)) * 1000 / duration
        if peak is None or speed > peak:
            peak, peak_line = speed, cue.line
    return TrackStats(coverage, None if peak is None else round(peak, 1), peak_line, longest)


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return number


def load_reference(path: Path) -> list[Cue]:
    cues, errors = parse(read_source(path))
    if errors:
        error = errors[0]
        raise ValueError(f"line {error.line}: {error.message}")
    for i, cue in enumerate(cues):
        if cue.end <= cue.start:
            raise ValueError(f"line {cue.line}: end must be later than start")
        if i and cue.start < cues[i - 1].start:
            raise ValueError(f"line {cue.line}: cues are out of order")
    return cues


def compare_timing(
    cues: list[Cue], reference: list[Cue], tolerance_ms: int = 0, *, summarize: bool = False
) -> list[Finding]:
    # A missing cue shifts every subsequent pair. Resolve that before comparing times.
    if len(cues) != len(reference):
        return [
            Finding(
                1, "COUNT", f"Cue count differs ({len(cues)} here, {len(reference)} in reference)."
            )
        ]
    if summarize and len(cues) > 1:
        shift = cues[0].start - reference[0].start
        if abs(shift) > tolerance_ms and all(
            cue.start - ref.start == cue.end - ref.end == shift
            for cue, ref in zip(cues, reference)
        ):
            timing, correction = ("late", "earlier") if shift > 0 else ("early", "later")
            message = (
                f"All {len(cues)} cues are {abs(shift)} ms {timing}. "
                f"Shift {abs(shift)} ms {correction} to match the reference."
            )
            return [Finding(cues[0].line, "OFFSET", message)]

    findings = []
    for cue, original in zip(cues, reference):
        start = cue.start - original.start
        end = cue.end - original.end
        if max(abs(start), abs(end)) > tolerance_ms:
            message = f"Reference line {original.line}. Start {start:+d} ms, end {end:+d} ms."
            findings.append(Finding(cue.line, "SYNC", message))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "files", nargs="+", type=Path, metavar="file", help="SRT or WebVTT files, or - for stdin"
    )
    parser.add_argument("--max-cps", type=positive, default=20, help="characters per second (20)")
    parser.add_argument("--max-width", type=positive, default=42, help="characters per line (42)")
    parser.add_argument("--max-lines", type=positive, metavar="N", help="maximum lines per cue")
    parser.add_argument(
        "--min-duration-ms",
        type=positive,
        metavar="N",
        default=0,
        help="minimum time on screen in ms",
    )
    parser.add_argument(
        "--min-gap-ms",
        type=positive,
        metavar="N",
        default=0,
        help="minimum gap between cues in ms",
    )
    parser.add_argument(
        "--stats", action="store_true", help="show coverage, peak reading speed and longest line"
    )
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    parser.add_argument(
        "--duration",
        type=video_duration,
        metavar="TIME",
        help="video length in seconds (6.8) or HH:MM:SS,mmm (00:00:06,800)",
    )
    parser.add_argument(
        "--reference", type=Path, metavar="SOURCE", help="compare cue timings by position"
    )
    parser.add_argument(
        "--tolerance-ms",
        type=int,
        metavar="N",
        help="allow up to N ms per boundary with --reference (0)",
    )
    options = parser.parse_intermixed_args(argv)
    if options.reference == Path("-"):
        parser.error("--reference requires a file")
    if options.tolerance_ms is not None:
        if options.reference is None:
            parser.error("--tolerance-ms requires --reference")
        if options.tolerance_ms < 0:
            parser.error("--tolerance-ms must be nonnegative")
    try:
        reference = load_reference(options.reference) if options.reference else None
    except (OSError, ValueError) as exc:
        print(f"subcek: reference: {exc}", file=sys.stderr)
        return 2
    if options.files.count(Path("-")) > 1:
        parser.error("stdin (-) can only be used once")
    batch = len(options.files) > 1
    reports = []
    status = 0
    for index, path in enumerate(options.files, 1):
        try:
            cues, findings = check_file(path, options, reference)
        except (OSError, UnicodeError) as exc:
            status = 2
            if options.json and batch:
                reason = "encoding" if isinstance(exc, UnicodeError) else "read"
                reports.append({"input": index, "error": reason})
            else:
                prefix = f"{path}: " if batch and isinstance(exc, UnicodeError) else ""
                print(f"subcek: {prefix}{exc}", file=sys.stderr)
            continue

        status = max(status, int(bool(findings)))
        stats = track_stats(cues) if options.stats else None
        if options.json:
            report = {"cues": len(cues), "findings": [asdict(item) for item in findings]}
            if stats is not None:
                report["stats"] = asdict(stats)
            reports.append({"input": index, **report} if batch else report)
        else:
            for item in findings:
                print(f"{path}:{item.line}  {item.code}  {item.message}")
            cue_label = "cue" if len(cues) == 1 else "cues"
            issue_label = "finding" if len(findings) == 1 else "findings"
            prefix = f"{path}: " if batch else ""
            print(f"{prefix}{len(cues)} {cue_label} checked, {len(findings)} {issue_label}")

            if stats is not None:
                print(f"{prefix}{stats.summary()}")

    if reports:
        print(json.dumps({"files": reports} if batch else reports[0]))
    return status


def read_source(path: Path) -> str:
    if path == Path("-"):
        data = sys.stdin.buffer.read()
    elif path.is_file():
        data = path.read_bytes()
    else:
        raise OSError(f"Not a regular file: {path}")

    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        raise UnicodeError("UTF-32 input is unsupported")
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    text = data.decode("utf-16" if utf16 else "utf-8-sig")
    if "\x00" in text:
        raise UnicodeError("Unexpected NUL. Use UTF-8 or UTF-16 with a BOM.")
    return text


def check_file(
    path: Path, options: argparse.Namespace, reference: list[Cue] | None
) -> tuple[list[Cue], list[Finding]]:
    source = read_source(path)
    cues, findings = parse(source)
    if reference is not None and not findings:
        findings.extend(
            compare_timing(cues, reference, options.tolerance_ms or 0, summarize=not options.json)
        )
    findings.extend(
        inspect(
            cues,
            options.max_cps,
            options.max_width,
            duration_us=options.duration,
            min_duration_ms=options.min_duration_ms,
            min_gap_ms=options.min_gap_ms,
            max_lines=options.max_lines,
        )
    )
    findings.sort(key=lambda item: item.line)
    return cues, findings


if __name__ == "__main__":
    raise SystemExit(main())
