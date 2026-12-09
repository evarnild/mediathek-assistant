<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §4 KonMari record

outcome: kept
base: 3f23ae3

## Tidied
- c12a21a — src/mediathek/baseline.py — the two copies of `TEXTS["invalid_arguments"].format(problems=_problems(error))` (`_search`, `_Loop.run_tool`) became one helper, `_invalid_arguments` (principle 5)
- b99d47c — src/mediathek/baseline.py — the two copies of `TEXTS[...].format(detail=error)[:_ERROR_MAX]` (`_search`, `_subtitles`) became one helper, `_client_error`, so the cut of a client error has one home (principles 4 and 5)

## Looked at and left
- `baseline._problems` repeats `cli._describe`'s `loc: msg` format. A shared helper needs a home in the core, because `baseline` cannot import `cli`. None of `state`, `subtitles` or `search` is about formatting validation errors, so putting it in one of them would break principle 6. It is proposed below.
- `_Loop.partial` and the success return in `_Loop.run` both call `build_answer(self.question, draft, self.state.seen, self.state.read, …)`. Folding them into one method saves no lines, and it would move the `complete=False` line that the reviewed mutants target. Left as it is.
- `load_texts` and `load_prompt` both read `files("mediathek") / "prompts" / <name>`. They are two one-line reads of two different files, and the load-path mutants (L01, L03, L04) sit on them. Left as it is.
- `baseline._line` versus `cli._clean`: they differ in purpose. `_line` collapses whitespace for the model, and `_clean` also strips terminal controls for printing. `baseline._hit_line` versus `cli._hit_line`: they produce different layouts for different readers. Both pairs stay apart.
- The `model call failed: …[:_ERROR_MAX]` text in `_Loop.call_model` is a run-stop reason, not a `TEXTS` tool reply, so it stays outside `_client_error`.
- Test overlaps (the two latency tests, the three unknown-tool tests): merging them would change assertions, which is out of reach.

## Proposed refactor intents
- refactor: one core home for formatting a pydantic validation error as `loc: msg` (today `cli._describe` and `baseline._problems`). This could be a small new core module, added to the layer table in `tests/test_architecture.py` and to `docs/architecture.md`.
- refactor (tests): merge the overlapping latency tests and the unknown-tool tests in `tests/test_baseline.py`, with assertions that keep every mutant they kill.
