"""Subtitles as timestamped text: safe TTML parsing.

Pure: no I/O. Fetching, caching and the "no subtitles" markers live in `api.py`. Subtitle
text is untrusted data (outline): this module only returns it, never interprets it.
"""

import codecs
import math
import re
import xml.etree.ElementTree as ET
from xml.etree.ElementTree import Element

from pydantic import BaseModel, ConfigDict

from mediathek.search import MediathekError

MAX_BYTES = 2 * 1024 * 1024  # spec B4: a 90-minute programme's TTML is a few hundred KB
TTML_NAMESPACE = "http://www.w3.org/ns/ttml"
PARAMETER_NAMESPACE = "http://www.w3.org/ns/ttml#parameter"
DEFAULT_FRAME_RATE = 30.0
DEFAULT_TICK_RATE = 1.0


class SubtitleError(MediathekError):
    """The subtitles are unusable: not XML, not TTML, too large or refused as hostile."""


class SubtitlesUnavailable(SubtitleError):
    """The broadcaster has no subtitles at this URL (HTTP 404 or 410)."""


class Cue(BaseModel):
    """One timed line of subtitles.

    Interpretation (spec): the outline's `[(start, end, text)]` as a named, typed model
    holding the same three values.
    """

    model_config = ConfigDict(frozen=True)

    start_s: float
    end_s: float
    text: str


class ParseResult(BaseModel):
    """The cues of a document, and how many cues were dropped for unusable timing."""

    model_config = ConfigDict(frozen=True)

    cues: tuple[Cue, ...]
    dropped: int


class Subtitles(BaseModel):
    """The parsed subtitles of one URL."""

    model_config = ConfigDict(frozen=True)

    url: str
    cues: tuple[Cue, ...]
    dropped: int
    from_cache: bool


_DECLARATION = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_XML_ENCODING = re.compile(rb"""^<\?xml[^>]*?\sencoding\s*=\s*["']([A-Za-z0-9._-]+)["']""")
_CLOCK = re.compile(r"^(\d+):(\d{2}):(\d{2})(?:\.(\d+)|:(\d+))?$")
_OFFSET = re.compile(r"^(\d+(?:\.\d+)?|\.\d+)(ms|h|m|s|f|t)$")


def format_timestamp(seconds: float) -> str:
    """`hh:mm:ss` for a cue's start time, rounded down (hours may pass 24)."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _decode(data: bytes) -> str:
    """UTF-8 with or without a BOM, UTF-16 with a BOM, or as the XML declaration says."""
    try:
        if data.startswith(codecs.BOM_UTF8):
            return data.decode("utf-8-sig")
        if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            return data.decode("utf-16")
        # UTF-16 without a BOM: its NUL bytes would hide `<!DOCTYPE` from the check below,
        # so decode it as UTF-16 first.
        if data.startswith(b"<\x00"):
            return data.decode("utf-16-le")
        if data.startswith(b"\x00<"):
            return data.decode("utf-16-be")
        match = _XML_ENCODING.match(data)
        if match is not None:
            try:
                return data.decode(match.group(1).decode("ascii"))
            except LookupError:
                pass  # an unknown encoding name: fall back to UTF-8, as the spec says
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise SubtitleError("not decodable text") from error


def _local(tag: str) -> str:
    return tag.rpartition("}")[2]


def _in_ttml(tag: str) -> bool:
    return not tag.startswith("{") or tag.startswith(f"{{{TTML_NAMESPACE}}}")


def _rate(root: Element, name: str, default: float) -> float:
    raw = root.get(f"{{{PARAMETER_NAMESPACE}}}{name}")
    try:
        value = float(raw) if raw is not None else default
    except ValueError:
        return default
    return value if value > 0 else default


def _time(text: str, frame_rate: float, tick_rate: float) -> float | None:
    """Seconds for a TTML time expression, or None when it is not a usable one.

    Hostile numbers (thousands of digits, values past the float range) are not usable.

    Interpretation (spec): times are kept as written. ARD's habit of starting at 10:00:00 is
    not corrected here; that needs a per-broadcaster rule nobody has verified.
    """
    try:
        seconds = _seconds(text.strip(), frame_rate, tick_rate)
    except (ValueError, OverflowError):  # int() refuses 4300+ digits; float() of ~310+ overflows
        return None
    return seconds if seconds is not None and math.isfinite(seconds) else None


def _seconds(text: str, frame_rate: float, tick_rate: float) -> float | None:
    clock = _CLOCK.match(text)
    if clock is not None:
        hours, minutes, seconds, fraction, frames = clock.groups()
        total = int(hours) * 3600 + int(minutes) * 60 + int(seconds)
        if fraction is not None:
            return total + float(f"0.{fraction}")
        if frames is not None:
            # Interpretation (spec): the frame rate default of 30 follows TTML; EBU-TT-D
            # files declare their own `ttp:frameRate` (usually 25), so it rarely matters.
            return total + int(frames) / frame_rate
        return float(total)
    offset = _OFFSET.match(text)
    if offset is None:
        return None
    value, unit = float(offset.group(1)), offset.group(2)
    scale = {"h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}
    if unit in scale:
        return value * scale[unit]
    return value / (frame_rate if unit == "f" else tick_rate)


def _text(paragraph: Element) -> str:
    """All descendant text, each `<br/>` as a space, whitespace collapsed (iterative: hostile
    nesting must not hit the recursion limit)."""
    parts: list[str] = []
    stack: list[Element | str] = [paragraph]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            parts.append(item)
            continue
        if item is not paragraph and item.tail:
            stack.append(item.tail)
        if _local(item.tag) == "br":
            parts.append(" ")
            continue
        stack.extend(reversed(list(item)))
        if item.text:
            parts.append(item.text)
    return " ".join("".join(parts).split())


def _cue(paragraph: Element, frame_rate: float, tick_rate: float) -> Cue | None:
    """The cue for a `<p>`, or None when its timing is unusable (counted by the caller)."""
    begin_text = paragraph.get("begin")
    begin = None if begin_text is None else _time(begin_text, frame_rate, tick_rate)
    if begin is None:
        return None
    end_text, dur_text = paragraph.get("end"), paragraph.get("dur")
    if end_text is not None:
        end = _time(end_text, frame_rate, tick_rate)
    elif dur_text is not None:
        duration = _time(dur_text, frame_rate, tick_rate)
        end = None if duration is None else begin + duration
        if end is not None and not math.isfinite(end):
            end = None
    else:
        end = None
    if end is None or end < begin:  # end == begin is a legitimate instant cue
        return None
    return Cue(start_s=begin, end_s=end, text=_text(paragraph))


def parse_ttml(data: bytes) -> ParseResult:
    """TTML bytes to cues in document order. Raises `SubtitleError` for hostile or non-TTML input.

    A `<p>` in the TTML namespace (or none) with usable timing is a cue. A cue with no text is
    left out silently; one with unusable timing (no begin, an unparsable time, no end or dur,
    end before begin) is left out and counted in `dropped`. Style, region and speaker
    attributes are ignored.
    """
    if len(data) > MAX_BYTES:
        raise SubtitleError("too large")
    text = _decode(data)
    if "\x00" in text:  # illegal in XML 1.0, and a way to hide markup from the check
        raise SubtitleError("not XML")
    # Interpretation (spec): refuse any DOCTYPE or ENTITY instead of adding defusedxml.
    # Subtitle files never need one, and this rules out entity expansion and external
    # entities. The check runs on the decoded text, in any case, and before the parser sees
    # anything.
    if _DECLARATION.search(text):
        raise SubtitleError("document type declarations are not allowed")
    try:
        root = ET.fromstring(text.removeprefix("\ufeff"))
    except ET.ParseError as error:
        raise SubtitleError("not XML") from error
    if _local(root.tag) != "tt":
        raise SubtitleError("not TTML: the root element is not tt")
    frame_rate = _rate(root, "frameRate", DEFAULT_FRAME_RATE)
    tick_rate = _rate(root, "tickRate", DEFAULT_TICK_RATE)
    cues: list[Cue] = []
    dropped = 0
    for element in root.iter():
        if _local(element.tag) != "p" or not _in_ttml(element.tag):
            continue
        cue = _cue(element, frame_rate, tick_rate)
        if cue is None:
            dropped += 1
        elif cue.text:
            cues.append(cue)
    return ParseResult(cues=tuple(cues), dropped=dropped)
