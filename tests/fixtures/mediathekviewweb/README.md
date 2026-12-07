# MediathekViewWeb test fixtures

Responses the test suite reads instead of calling the service. No test
reaches the network.

Every file is `{"request": <the JSON body sent>, "response": <the service's
JSON>}`.

## Recorded

These were recorded live on 2026-12-07 by the §2 coordinator, with the
owner's yes at spec acceptance. That was 2 requests, sent with the User-Agent
`mediathek-assistant/0.1.0 (research prototype)` and spaced more than 1 s
apart.

| File | Request |
| --- | --- |
| `hits_hitzewelle_zdf.json` | terms `hitzewelle` over title, topic and description, channel `zdf`, newest first, size 3 |
| `empty_no_match.json` | terms `xqzvnomatchzzq`, no channel, size 3 |

When they were recorded, they were trimmed:

- at most 3 hits;
- `description` cut to 300 characters;
- every `url_video*` field removed.

Re-record them with `tools/record_fixtures.py`, run by a person and never
by the tests.

## Hand-written

`service_error.json`, `malformed.json` and `incomplete_hit.json`, added by
the implementer, follow the recorded files' shape. They are marked as
hand-written here.

## Not the dataset

This folder is a test fixture, not a copy of the film list. That is how the
§2 spec reads the outline's "don't publish the dataset", and the owner
accepted that reading. The caps (at most 5 files, 3 hits each) are enforced
by `tests/test_fixtures.py`.
