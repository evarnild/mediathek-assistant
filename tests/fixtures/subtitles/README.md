# Subtitle test fixtures

TTML files the test suite reads instead of calling a broadcaster. No test
reaches the network.

## Recorded

`zdf_ebu_tt_d.xml` is a real EBU-TT-D-Basic-DE file from the ZDF
Mediathek (the `url_subtitle` of the §2 fixture), fetched once on 2026-12-07
by the §3 coordinator with the owner's yes. It was trimmed to its first 20
`<p>` cues; the head, styling and attributes are kept as they were. The full
sample stays in gitignored `data/samples/`.

Re-record with `tools/record_fixtures.py --subtitles <url>`, run by a person
and never by the tests.

## Hand-written

These follow the recorded file's shape and were written by the implementer:

- `frames_25.xml`, `frames_default.xml`: frame times with and without
  `ttp:frameRate`;
- `offsets.xml`: `ms`, `s` and `t` offsets with `ttp:tickRate`;
- `dur.xml`: `dur` instead of `end`;
- `nested_br.xml`: nested `<span>` and `<br/>`;
- `end_before_begin.xml`: a cue with `end < begin`;
- `doctype_entity.xml`: a DOCTYPE and entities, billion-laughs shape;
- `not_xml.txt`: not XML;
- `non_ttml_root.xml`: an XML document whose root is not `tt`;
- `empty_body.xml`: a TTML document with an empty `<body>`.

## Not the dataset

Twenty cues of one broadcast's subtitles are a test fixture, not a copy of
the Mediathek, the same reading as the §2 fixtures (outline: "don't publish
the dataset"). The caps (at most 12 files, at most 20 cues in the recorded
file) are enforced by `tests/test_fixtures.py`.
