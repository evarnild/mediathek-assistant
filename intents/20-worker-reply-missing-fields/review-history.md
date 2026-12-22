<!-- generated-by: mediathek-assistant/review@0.5.0 -->
# Round 1 (history)

§20 review, round 1 — A search worker's reply sometimes carries neither `hits` nor `confidence`

**What changed.** The search worker now asks the cheap model not to think, and a reply that is still cut off says so in the gap instead of "Field required".

**Verdict.** rework — 1 finding needs rework, 0 of them your decision.

**You.** Nothing yet: the auto run fixes one wrong sentence in a code comment (F1) and reviews again; the live check comes after that.

- verdict: rework
- tier: attested
- reviewed-commit: c4f94b2cab30b85b77ab872f5dd11b3a5eaf1799
- round: 1
- sampled: no
- run: auto
- live-check: owed
- diff-read: not-needed

## Findings

**F1 · LOW** `src/mediathek/nodes.py:200` — the comment misstates the trace finding (pass 6).
- It says "13 of 23 worker calls stopped at `max_tokens` and lost their briefs".
- The plan's trace finding says 13 calls were cut off, and that the 5 failed workers had both their calls among them. That is 10 calls and 5 lost briefs. The other 3 cut-off calls did not cost a brief.
- The code itself is right.

Needs rework: make the comment match the plan, for example "13 of 23 worker calls stopped at `max_tokens`, and 5 workers lost their briefs." Comment only; no code or test changes.

## The change

- `src/mediathek/baseline.py` (`make_model`) — takes an optional `thinking` and passes it to `ChatAnthropic`. Without it, no `thinking` key is sent, as before (subtask 1).
- `src/mediathek/nodes.py` (`WORKER_THINKING`, `worker_model`) — the worker's requests now carry `thinking: {"type": "disabled"}`, so the 1,024-token cap goes to the reply (subtask 1).
- `src/mediathek/nodes.py` (`_cut_off`, `CUT_OFF`, the reply loop) — an invalid reply that stopped at `max_tokens` is reported as `reply: cut off at the output cap of <cap> tokens`, in the retry's correction and in the final gap. The cap comes from `settings`. The check runs after the refusal check and after validation, so a valid reply is always used (subtask 2).
- `tests/test_nodes.py` — the worker guard's ban on `thinking` became an exact assertion, as the plan and commit `33c2af6` say. There are new tests for the cut-off cases, one of them through the real `ChatAnthropic`.
- `tests/test_baseline.py` — the baseline guard now also bans `thinking`, for both models, forced and unforced.
- `intents/20-…/plan.md`, `metadata.yml` — only `## Progress` was added to the plan; status and auto-run fields changed.

## Read before approving

Optional at this tier. The one hunk that decides behaviour:

- `src/mediathek/nodes.py:320-322`
  ```python
              problems = checked
              if _cut_off(raw):  # §20: missing fields are the cap's doing, so name the cap
                  problems = [CUT_OFF.format(cap=settings.worker_max_output_tokens)]
  ```
  It is reached only when the reply was neither a refusal nor valid. Moving it ahead of validation, or hard-coding the cap, fails a test (M23, M15).

## Live check

- owed: rule 1 (`nodes.py`, `baseline.py`) and rule 3 (the first two "Not checked" items).
- Why most steps are the owner's: `mediathek research` makes paid model calls and live MediathekViewWeb requests, and the agent has no sandbox for either.
- Worktree for every step: `C:/Users/eric/src/mediathek-assistant-wt/20-worker-reply-missing-fields`. No port is needed.
- steps:
  1. [agent] The real worker and the real Anthropic SDK against a local stub server; nothing leaves the machine. Save this as `stub.py` in the evidence folder:
     ```python
     import json, os, sys, threading
     from http.server import BaseHTTPRequestHandler, HTTPServer

     sys.path.insert(0, "tests")
     seen, valid_second = [], sys.argv[1] == "recover"


     class Stub(BaseHTTPRequestHandler):
         def log_message(self, *a):
             pass

         def do_POST(self):
             body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
             seen.append(body)
             ok = valid_second and len(seen) == 2
             args = {"hits": [{"id": t.IDS[0], "why": "x"}], "confidence": "high"} if ok else {}
             out = json.dumps(
                 {
                     "id": "m",
                     "type": "message",
                     "role": "assistant",
                     "model": body["model"],
                     "content": [
                         {"type": "tool_use", "id": "toolu_x", "name": "WorkerReply", "input": args}
                     ],
                     "stop_reason": "tool_use" if ok else "max_tokens",
                     "stop_sequence": None,
                     "usage": {"input_tokens": 10, "output_tokens": 600},
                 }
             ).encode()
             self.send_response(200)
             self.send_header("content-type", "application/json")
             self.send_header("content-length", str(len(out)))
             self.end_headers()
             self.wfile.write(out)


     srv = HTTPServer(("127.0.0.1", 0), Stub)
     threading.Thread(target=srv.serve_forever, daemon=True).start()
     os.environ["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{srv.server_port}"
     import test_nodes as t
     from mediathek.config import Settings
     from mediathek.nodes import make_search_worker, worker_model

     s = Settings(_env_file=None, anthropic_api_key="sk-fake", worker_max_output_tokens=600)
     model = worker_model(s)
     assert "127.0.0.1" in str(model.anthropic_api_url)
     (r,) = make_search_worker(model, t.searcher(), s)(t.task(), {})["worker_results"]
     print([(b["model"], b["max_tokens"], b.get("thinking")) for b in seen])
     print("hits", len(r.hits), "gaps", r.gaps)
     ```
     From the worktree root, run `PYTHONDONTWRITEBYTECODE=1 .venv/Scripts/python <evidence folder>/stub.py twice`, then the same with `recover`.
     — you should see, both times, two requests, each `('claude-haiku-5-5', 600, {'type': 'disabled'})`. Then:
     - `twice`: `hits 0`, and the only gap is `worker 1: no valid result after 2 attempts: reply: cut off at the output cap of 600 tokens`;
     - `recover`: `hits 1 gaps ()`.
  2. [owner only — paid Anthropic calls and live MediathekViewWeb requests, no sandbox] In the worktree, with the local Langfuse running at http://localhost:3000, load the keys with `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`. Then run the heatwave question twice, because three of its workers failed on 2026-12-13:
     `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
     — you should see: no gap containing `Field required`; every worker with candidates shows hits or a gap that names its cause; no traceback; no `thinking` or sampling-parameter error.
  3. [owner only — as step 2] `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`, then `uv run mediathek research "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der Nord- und Ostsee?"`
     — you should see: the same as step 2.
  4. [owner only — your Langfuse instance and the traces of steps 2 and 3] Open the four `mediathek-graph` traces and look at the `claude-haiku-5-5` generations under the search workers. Leave out the `subtitle_reader` ones: they still think by default.
     — you should see: a stop reason other than `max_tokens`, 0 reasoning tokens, and output below 1,024 tokens.
  5. [owner only — needs the output of steps 2 and 3] Judge whether each worker's picks and their `why` still suit the brief, compared with the §15 and §16 runs of 2026-12-13.
- If a gap says `reply: cut off at the output cap of 1024 tokens`, record it. The plan says this isn't a failure of this fix; the cap is then the next question.

## Not checked

- **Whether the live API accepts `disabled` for `claude-haiku-5-5`.** The library builds and sends the request, and `experiments/tagger/label.py` uses the same setting, citing the API reference. I made no real call.
- **Pick quality and reply length without thinking.** The 815-token maximum, and so the 209 tokens of headroom, was measured with thinking on. Without it the model could write more visible text.
- **The Langfuse trace figures** (23 calls, 13 cut off, 5 failed workers, the token ranges). They are the coordinator's reading; I did not open Langfuse.
- **The subtitle reader has the same exposure.** It is the same model with a 1,024-token cap and default thinking, and `ask_checked` doesn't name a cut-off. The plan leaves it alone on the owner's word, and its 4 traced calls all finished. When §18 moves the worker onto `ask_checked`, the cut-off check has to move with it.
- **A refusal that also carries a valid `WorkerReply` call.** No test pins that the refusal wins (M26). That code is older than this branch and unchanged by it.

---
Evidence: what the verdict rests on.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass — only the planned files changed; the plan above its Progress marker is untouched |
| 2 | Type check | pass |
| 3 | Behaviour against the reproduction | pass — cut off twice gives the truthful gap; cut off then valid keeps the brief |
| 4 | Tests prove the behaviour | pass — 24 of 26 mutants killed; neither survivor is a gap in this change's tests |
| 5 | Conventions | pass — models faked, the cap read from `settings`, layers respected |
| 6 | Numbers in prose | findings (1): F1 |
| 7 | Documentation | pass — `README.md`, `CLAUDE.md` and `.env.example` don't describe the worker's thinking, and what they say is still true |
| 8 | Guardrails and hygiene | pass — no new dependency, no lint suppression; the only key in the diff is a fake sentinel |
| 9 | Repository footguns | pass — the real payload is built offline, and `stop_reason` reaches `response_metadata` through `ChatAnthropic` |
| 10 | Architecture | pass — `make_model` still owns how a model is built (principle 4), and the core knows nothing of models (principle 1) |

**Tier:** Attested, set by the path table (`src/**` outside the Reviewed list, plus tests). `review_tier` is empty and there is no HIGH or CRITICAL finding.

**The tests prove the behaviour; they don't merely pass.** With the branch's `test_nodes.py` and `test_baseline.py` on `main`'s source, 6 tests fail and 170 pass. The six are the renamed worker guard (`KeyError: 'thinking'`), `test_a_reply_cut_off_twice_says_so`, the three cut-off shapes and the real-model-class test. The other new tests pass on `main` because they pin behaviour that must not change.

**Only the worker's request changed.** I built the payloads on `main` and on the branch for the planner, worker, reader, synthesiser, and the baseline with both models, forced and unforced. The only difference is the worker's added `thinking` block.

**Numbers on the current base:**
- The worst case still holds: 2 × 1,024 output tokens per worker, 10,240 for five workers, 5.1% of 200,000. `ATTEMPTS` is still 2, and `src/` has no `max_model_calls`.
- `baseline.py` went from 494 to 499 lines and `nodes.py` from 352 to 373, as Progress says. The limit is 500, so `baseline.py` passes.
- A trial merge on copies with §17's current branch gave no conflicts in either file, with `baseline.py` at 495 lines.

## Type check

```
type-check: PASS (intent 20, fix)
  note:  4 file(s), 147 line(s) changed outside intents/.
```
Exit 0.

## Mutants

Each mutant ran first against `test_nodes.py` and `test_baseline.py`, stopping at the first failure. Survivors then ran against the full suite. "Killed by" names that first failure.

| Mutant | Result |
| --- | --- |
| M13 `nodes.py:92`: `isinstance(message, AIMessage)` → `message is not None` | survived (full suite, 972 passed). Equivalent here: the worker only passes it the model's reply, which is an `AIMessage` |
| M26 `nodes.py`, worker loop, line not in this diff: `if refusal is not None:` → `if refusal is not None and not isinstance(_reply_problems(_tool_args(raw, "WorkerReply")), WorkerReply):` | survived (full suite, 972 passed). Existing code, see "Not checked" |
| M1 `baseline.py`: `thinking=thinking` removed | killed by `test_a_cut_off_reply_from_the_real_model_class` |
| M2 `disabled` as the default in `make_model` | killed by `test_the_planner_model_is_the_strong_model_with_its_own_limit` |
| M3 `disabled` for every `cheap` model | killed by `test_make_model_builds_the_configured_chat_model[cheap-…]` |
| M4 `worker_model` doesn't pass it | killed by `test_a_cut_off_reply_from_the_real_model_class` |
| M5 `adaptive` · M6 `between_tools` instead of `disabled` | both killed by `test_a_cut_off_reply_from_the_real_model_class` |
| M7 the worker's `max_tokens` dropped | killed by `test_the_worker_request_turns_thinking_off_…` |
| M8 the worker on the strong model | killed by `test_a_cut_off_reply_from_the_real_model_class` |
| M9 `"max_tokens"` → `"length"` | killed by `test_a_reply_cut_off_twice_says_so` |
| M10 `==` → `!=` · M12 `and` → `or` in `_cut_off` | both killed by `test_a_why_over_200_characters_is_an_invalid_reply_and_gets_the_retry` |
| M11 true for any stop reason | killed by `test_an_invalid_reply_with_another_stop_reason_names_the_fields` |
| M14 the cut-off branch disabled | killed by `test_a_reply_cut_off_twice_says_so` |
| M15 cap hard-coded to 1024 · M16 the planner's cap | both killed by `test_a_reply_cut_off_twice_says_so` |
| M17 the gap's wording | killed by `test_a_reply_cut_off_twice_says_so` |
| M18 only when there is no tool call | killed by `test_a_reply_cut_off_twice_says_so` |
| M19 only when there is a tool call | killed by `test_every_cut_off_shape_gets_the_cut_off_gap[no tool call]` |
| M20 cut-off line added to the field errors, not replacing them | killed by `test_a_reply_cut_off_twice_says_so` |
| M21 only on the last attempt · M22 only on the first | both killed by `test_a_reply_cut_off_twice_says_so` |
| M23 cut-off checked before validation | killed by `test_a_valid_reply_that_stopped_at_max_tokens_is_used` |
| M24 a cut-off ends without the retry | killed by `test_a_reply_cut_off_twice_says_so` |
| M25 an effort added with `thinking` | killed by `test_the_worker_request_turns_thinking_off_…` |

F1's rework is comment-only, so no mutant is expected to change.

## Verified myself vs. taken on trust

**Ran myself, at `c4f94b2`:**
- verify, run in parts, all exit 0: `ruff check` clean; `ruff format --check`, 166 files; `mypy`, 43 files; `pytest`, 972 passed; kit tests, 679 of 679 passed in 148 s.
- `npm run check:intent`: PASS. `npm run sdlc:scan -- --sample-due auto --exclude 20`: `sampled: no`.
- Progress's five test files: 269 passed, as it says.
- The branch's tests on `main`'s source, the payload comparison, the 26 mutants and the trial merge with §17, all described above.
- The stub script from live-check step 1, in both modes: it printed what the step says. An earlier version of it showed `Field required` once, because I ran it while a mutant was in place. I repeated it on the restored source and it was correct.
- The library code the plan cites (langchain-anthropic 1.9.0): `disabled` is refused for Sonnet 5.5, with no check for Haiku 5.5.
- The mutated files were restored from backups and compared byte for byte. `git status --short` is clean, and I committed and pushed nothing.

**Taken on trust:**
- The Langfuse trace figures, and that the API accepts `disabled` on Haiku 5.5.
- The implementer's own run of 13 mutants; I ran my own set instead.
- The approvals quoted in `metadata.yml`.

**Coordinator, re-run**, at `c4f94b2` on 2026-12-22:
- **Coordinator, re-run:** verify, in parts: `ruff check` clean; `ruff format --check`, 166 files; `mypy`, 43 files; `pytest`, 972 passed; kit tests, 679 of 679 passed (`deliver.test.mjs` split by suite). Matches.
- **Coordinator, re-run:** `npm run check:intent`: PASS, 4 files, 147 lines. Matches.
- **Coordinator, re-run:** M13 (`nodes.py:92`) and M26 (`nodes.py:312`): both survived the full suite, 972 passed. Matches. `git status --short` clean afterwards.
- **Coordinator, read:** F1's comment (`nodes.py:199-200`) says what the finding quotes.
