"""The pure TTML parser (spec B1-B5, AC1-AC4). No I/O beyond reading the fixture files."""

from pathlib import Path
from xml.etree import ElementTree

import pytest

from mediathek.subtitles import (
    MAX_BYTES,
    Cue,
    SubtitleError,
    format_timestamp,
    parse_ttml,
)

SUBTITLES = Path(__file__).parent / "fixtures" / "subtitles"


def fixture(name: str) -> bytes:
    return (SUBTITLES / name).read_bytes()


def doc(body: str, attrs: str = "") -> bytes:
    return (
        f'<tt xmlns="http://www.w3.org/ns/ttml" '
        f'xmlns:ttp="http://www.w3.org/ns/ttml#parameter" {attrs}>'
        f"<body><div>{body}</div></body></tt>"
    ).encode()


def one(body: str, attrs: str = "") -> Cue:
    result = parse_ttml(doc(body, attrs))
    assert len(result.cues) == 1
    return result.cues[0]


def test_recorded_sample() -> None:
    result = parse_ttml(fixture("zdf_ebu_tt_d.xml"))
    cues = result.cues
    assert len(cues) == 20
    assert result.dropped == 0
    first = cues[0]
    assert first.start_s == pytest.approx(0.08)
    assert first.end_s == pytest.approx(1.88)
    assert first.text == "* Abenteuerliche Musik *"
    assert [c.start_s for c in cues] == sorted(c.start_s for c in cues)
    assert all(c.end_s >= c.start_s for c in cues)
    assert all(c.text and "<" not in c.text and "\n" not in c.text for c in cues)
    assert all(c.text == c.text.strip() and "  " not in c.text for c in cues)


def test_cue_is_frozen() -> None:
    cue = Cue(start_s=1.0, end_s=2.0, text="x")
    with pytest.raises(ValueError, match="frozen"):
        cue.text = "y"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("begin", "attrs", "expected"),
    [
        ("00:00:01.5", "", 1.5),
        ("00:01:01", "", 61.0),
        ("01:00:00.000", "", 3600.0),
        ("00:00:01:12", 'ttp:frameRate="25"', 1.48),
        ("00:00:01:12", "", 1.4),
        ("1.5s", "", 1.5),
        ("1500ms", "", 1.5),
        ("2m", "", 120.0),
        ("1h", "", 3600.0),
        ("25f", 'ttp:frameRate="25"', 1.0),
        ("60f", "", 2.0),
        ("100t", 'ttp:tickRate="10"', 10.0),
        ("100t", "", 100.0),
        ("  2s ", "", 2.0),
        ("30f", 'ttp:frameRate="0"', 1.0),
        ("30f", 'frameRate="25"', 1.0),
        ("30f", 'ttp:frameRate="abc"', 1.0),
    ],
)
def test_time_forms(begin: str, attrs: str, expected: float) -> None:
    cue = one(f'<p begin="{begin}" end="10h">x</p>', attrs)
    assert cue.start_s == pytest.approx(expected)
    assert cue.end_s == 36000.0


def test_end_time_forms_use_the_same_parser() -> None:
    cue = one('<p begin="0s" end="00:00:01:12">x</p>', 'ttp:frameRate="25"')
    assert cue.end_s == pytest.approx(1.48)


def test_dur_gives_begin_plus_dur() -> None:
    cue = one('<p begin="1s" dur="2s">x</p>')
    assert (cue.start_s, cue.end_s) == (1.0, 3.0)


def test_end_wins_over_dur() -> None:
    cue = one('<p begin="1s" end="4s" dur="2s">x</p>')
    assert cue.end_s == 4.0


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("frames_25.xml", [(1.48, 3.0)]),
        ("frames_default.xml", [(1.4, 3.0)]),
        ("offsets.xml", [(1.5, 2.0), (10.0, 15.0)]),
        ("dur.xml", [(1.0, 3.0)]),
    ],
)
def test_time_fixtures(name: str, expected: list[tuple[float, float]]) -> None:
    cues = parse_ttml(fixture(name)).cues
    assert len(cues) == len(expected)
    for cue, (start, end) in zip(cues, expected, strict=True):
        assert cue.start_s == pytest.approx(start)
        assert cue.end_s == pytest.approx(end)


def test_nested_spans_and_br() -> None:
    cues = parse_ttml(fixture("nested_br.xml")).cues
    assert [c.text for c in cues] == ["a b c", "Zeile1 Zeile2"]


def test_br_is_a_space_not_nothing() -> None:
    assert one('<p begin="0s" end="1s">Zeile1<br/>Zeile2</p>').text == "Zeile1 Zeile2"


def test_text_after_a_nested_element_is_kept_in_order() -> None:
    cue = one('<p begin="0s" end="1s">a<span>b<span>c</span>d</span>e<br/>f</p>')
    assert cue.text == "abcde f"


def test_deep_nesting_does_not_hit_the_recursion_limit() -> None:
    depth = 5000
    body = f'<p begin="0s" end="1s">{"<span>" * depth}x{"</span>" * depth}</p>'
    assert one(body).text == "x"


def test_empty_cues_are_dropped_silently() -> None:
    result = parse_ttml(doc('<p begin="0s" end="1s">  <br/> </p><p begin="1s" end="2s">ok</p>'))
    assert [c.text for c in result.cues] == ["ok"]
    assert result.dropped == 0


def test_end_before_begin_is_dropped_and_counted() -> None:
    result = parse_ttml(fixture("end_before_begin.xml"))
    assert [c.text for c in result.cues] == ["Gut"]
    assert result.dropped == 1


def test_end_equal_to_begin_is_kept() -> None:
    cue = one('<p begin="2s" end="2s">x</p>')
    assert cue.start_s == cue.end_s == 2.0


@pytest.mark.parametrize(
    "paragraph",
    [
        '<p end="1s">no begin</p>',
        '<p begin="soon" end="1s">unparsable begin</p>',
        '<p begin="0s" end="later">unparsable end</p>',
        '<p begin="0s" dur="later">unparsable dur</p>',
        '<p begin="0s">no end and no dur</p>',
        '<p begin="1:2:3" end="10h">bad clock</p>',
        '<p begin="00:00:01.5x" end="10h">trailing junk after a clock time</p>',
        '<p begin="1.5sx" end="10h">trailing junk after an offset</p>',
        f'<p begin="{"9" * 5000}:00:00" end="10h">hours with thousands of digits</p>',
        f'<p begin="00:00:01:{"9" * 5000}" end="10h">frames with thousands of digits</p>',
        f'<p begin="{"9" * 400}s" end="10h">an offset past the float range</p>',
        f'<p begin="{"9" * 400}:00:00" end="10h">400-digit hours overflow float</p>',
        f'<p begin="00:00:01:{"9" * 400}" end="10h">400-digit frames overflow float</p>',
        f'<p begin="0s" end="{"9" * 400}:00:00">a 400-digit hours end</p>',
        f'<p begin="0s" dur="{"9" * 400}:00:00">a 400-digit hours dur</p>',
        f'<p begin="0s" end="{"9" * 400}s">an end past the float range</p>',
        f'<p begin="1e308h" end="{"9" * 5}h">scientific notation is not a time</p>',
        f'<p begin="{"9" * 308}s" dur="{"9" * 308}s">begin plus dur past the float range</p>',
    ],
)
def test_unusable_timing_is_dropped_and_counted(paragraph: str) -> None:
    result = parse_ttml(doc(paragraph + '<p begin="0s" end="1s">ok</p>'))
    assert [c.text for c in result.cues] == ["ok"]
    assert result.dropped == 1


def test_non_ttml_paragraphs_are_ignored() -> None:
    xml = (
        b'<tt xmlns="http://www.w3.org/ns/ttml" xmlns:o="urn:other"><body>'
        b'<o:p begin="0s" end="1s">other</o:p><p begin="0s" end="1s">mine</p></body></tt>'
    )
    assert [c.text for c in parse_ttml(xml).cues] == ["mine"]


def test_no_namespace_is_accepted() -> None:
    xml = b'<tt><body><p begin="0s" end="1s">plain</p></body></tt>'
    assert [c.text for c in parse_ttml(xml).cues] == ["plain"]


def test_empty_body_has_no_cues() -> None:
    result = parse_ttml(fixture("empty_body.xml"))
    assert (result.cues, result.dropped) == ((), 0)


# -- hostile and wrong input ----------------------------------------------------------


def padded(size: int) -> bytes:
    head = b'<tt><body><p begin="0s" end="1s">x</p></body></tt><!--'
    tail = b"-->"
    return head + b"a" * (size - len(head) - len(tail)) + tail


def test_size_cap_boundary() -> None:
    at_cap = padded(MAX_BYTES)
    assert len(at_cap) == MAX_BYTES == 2 * 1024 * 1024
    assert len(parse_ttml(at_cap).cues) == 1
    with pytest.raises(SubtitleError, match="too large"):
        parse_ttml(at_cap + b" ")


@pytest.fixture
def no_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        pytest.fail("the XML parser saw a document that should have been refused first")

    monkeypatch.setattr(ElementTree, "fromstring", refuse)
    monkeypatch.setattr(ElementTree, "XML", refuse)


DECLARATION = "document type declarations are not allowed"
TT = '<tt xmlns="http://www.w3.org/ns/ttml"><body/></tt>'


@pytest.mark.parametrize(
    "data",
    [
        fixture("doctype_entity.xml"),
        f"<!DOCTYPE tt>{TT}".encode(),
        f"<!doctype tt>{TT}".encode(),
        f'<!ENTITY x "y">{TT}'.encode(),
        f"<!entity x 'y'>{TT}".encode(),
        b"\xef\xbb\xbf" + f"<!DOCTYPE tt>{TT}".encode(),
        ('<?xml version="1.0" encoding="UTF-16"?>' + f"<!DOCTYPE tt>{TT}").encode("utf-16"),
    ],
    ids=["billion-laughs", "upper", "lower", "entity", "entity-lower", "bom", "utf16"],
)
def test_declarations_are_refused_before_parsing(data: bytes, no_parse: None) -> None:
    with pytest.raises(SubtitleError, match=DECLARATION):
        parse_ttml(data)


@pytest.mark.parametrize("codec", ["utf-16-le", "utf-16-be"])
def test_declarations_in_utf16_without_a_bom_are_refused(codec: str, no_parse: None) -> None:
    with pytest.raises(SubtitleError, match=DECLARATION):
        parse_ttml(f"<!DOCTYPE tt>{TT}".encode(codec))
    with pytest.raises(SubtitleError, match=DECLARATION):
        parse_ttml((SUBTITLES / "doctype_entity.xml").read_text("utf-8").encode(codec))


def test_nul_in_the_decoded_text_is_refused(no_parse: None) -> None:
    with pytest.raises(SubtitleError, match="not XML"):
        parse_ttml(" <!DOCTYPE tt>".encode("utf-16-le") + TT.encode())


def test_bomless_utf16_cues_parse() -> None:
    xml = '<tt><body><p begin="0s" end="1s">Grüße</p></body></tt>'
    assert parse_ttml(xml.encode("utf-16-le")).cues[0].text == "Grüße"


def test_text_after_a_paragraph_is_not_part_of_it() -> None:
    cue = one('<div><p begin="0s" end="1s">a</p>stray</div>')
    assert cue.text == "a"


def test_the_word_doctype_in_a_cue_is_not_a_declaration() -> None:
    cue = one('<p begin="0s" end="1s">The DOCTYPE and ENTITY words</p>')
    assert cue.text == "The DOCTYPE and ENTITY words"


def test_utf8_bom_and_declared_latin1_decode() -> None:
    body = '<tt><body><p begin="0s" end="1s">Grüße</p></body></tt>'
    assert parse_ttml(b"\xef\xbb\xbf" + body.encode()).cues[0].text == "Grüße"
    declared = '<?xml version="1.0" encoding="ISO-8859-1"?>' + body
    assert parse_ttml(declared.encode("latin-1")).cues[0].text == "Grüße"
    unknown = '<?xml version="1.0" encoding="no-such-codec"?>' + body
    assert parse_ttml(unknown.encode()).cues[0].text == "Grüße"
    utf16 = ('<?xml version="1.0" encoding="UTF-16"?>' + body).encode("utf-16")
    assert parse_ttml(utf16).cues[0].text == "Grüße"


def test_undecodable_bytes() -> None:
    with pytest.raises(SubtitleError, match="not decodable"):
        parse_ttml(b"<tt>\xff\xfe\xfa</tt>")


def test_not_xml() -> None:
    with pytest.raises(SubtitleError, match="not XML"):
        parse_ttml(fixture("not_xml.txt"))
    with pytest.raises(SubtitleError, match="not XML"):
        parse_ttml(b"")


def test_non_ttml_root() -> None:
    with pytest.raises(SubtitleError, match="not TTML"):
        parse_ttml(fixture("non_ttml_root.xml"))


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0.0, "00:00:00"),
        (1.999, "00:00:01"),
        (59.9, "00:00:59"),
        (3600.0, "01:00:00"),
        (90_061.5, "25:01:01"),
    ],
)
def test_format_timestamp_rounds_down(seconds: float, text: str) -> None:
    assert format_timestamp(seconds) == text
