<!-- generated-by: mediathek-assistant/review@0.5.0 -->
# §20 review, round 2 — A search worker's reply sometimes carries neither `hits` nor `confidence`

**What changed.** The search worker now asks the cheap model not to think, and a reply that is still cut off says so in the gap instead of "Field required".

**Verdict.** attest — no finding needs rework; approve if you agree (Attested tier: this report is the review).

**You.** Run `/live-check 20`, do its owner-only steps and approve the result; then `/deliver 20`.

verdict: attest
tier: attested
reviewed-commit: d509d876219da4ac89e2fd5c1dff41cf744145e3
round: 2
sampled: no
run: auto
live-check: owed
diff-read: not-needed

## Findings

None. Round 1's F1 is fixed in `216f8b1`: the comment at `src/mediathek/nodes.py:199-201` now says 13 of 23 worker calls stopped at `max_tokens`, and 5 workers lost their briefs. That matches the plan's trace finding.

## The change

- `src/mediathek/baseline.py` (`make_model`) — takes an optional `thinking` and passes it to `ChatAnthropic`. Without it, no `thinking` key is sent, as before (subtask 1).
- `src/mediathek/nodes.py` (`WORKER_THINKING`, `worker_model`) — the worker's requests now carry `thinking: {"type": "disabled"}`, so the 1,024-token cap goes to the reply (subtask 1).
- `src/mediathek/nodes.py` (`_cut_off`, `CUT_OFF`, the reply loop) — an invalid reply that stopped at `max_tokens` is reported as `reply: cut off at the output cap of <cap> tokens`, in the retry's correction and in the final gap. The cap comes from `settings`. The check runs after the refusal check and after validation, so a valid reply is always used (subtask 2).
- `tests/test_nodes.py` — the worker guard's ban on `thinking` became an exact assertion, as the plan and commit `33c2af6` say. There are new tests for the cut-off cases, one of them through the real `ChatAnthropic`.
- `tests/test_baseline.py` — the baseline guard now also bans `thinking`, for both models, forced and unforced.
- `intents/20-…/` — the plan gained only `## Progress` entries, `metadata.yml` its status and auto-run fields, and `review.md` is this report.

**Since round 1** (`c4f94b2`), outside the intent's folder only the F1 comment changed.

## Read before approving

Optional at this tier. The one hunk that decides behaviour:

- `src/mediathek/nodes.py:321-323`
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
- result: pass pending owner
  - step 1 [agent]: pass, in both modes, at `c8ac5e9` (2026-12-22). **Coordinator, re-run:** both modes, output identical.
  - step 2 [owner only]: open
  - step 3 [owner only]: open
  - step 4 [owner only]: open
  - step 5 [owner only]: open
  - evidence: [live-check/result.md](live-check/result.md) and the private page <https://claude.ai/artifact/1nmfPqTohWKAwc6F9kzc1N>. The step has only console output, so there are no screenshots.

## Not checked

- **Whether the live API accepts `disabled` for `claude-haiku-5-5`.** The library builds and sends the request, and `experiments/tagger/label.py` uses the same setting, citing the API reference. I made no real call.
- **Pick quality and reply length without thinking.** The 815-token maximum, and so the 209 tokens of headroom, was measured with thinking on. Without it the model could write more visible text.
- **The Langfuse trace figures** (23 calls, 13 cut off, 5 failed workers, the token ranges). They are the coordinator's reading; I did not open Langfuse.
- **The subtitle reader has the same exposure.** It is the same model with a 1,024-token cap and default thinking, and `ask_checked` doesn't name a cut-off. The plan leaves it alone on the owner's word, and its 4 traced calls all finished. When §18 moves the worker onto `ask_checked`, the cut-off check has to move with it.
- **A refusal that also carries a valid `WorkerReply` call.** No test pins that the refusal wins (M26). That code is older than this branch and unchanged by it.
- **The mutants were not re-run this round.** The code they ran on is unchanged (see "Mutants").

## Earlier rounds

- r1: rework — F1 fixed

---
Evidence: what the verdict rests on.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass — only the planned files changed; the plan above its Progress marker is untouched |
| 2 | Type check | FAIL only for the owed live check, which is the owner's to clear, not rework |
| 3 | Behaviour against the reproduction | pass — cut off twice gives the truthful gap; cut off then valid keeps the brief |
| 4 | Tests prove the behaviour | pass — 24 of 26 mutants killed in round 1, carried over; neither survivor is a gap in this change's tests |
| 5 | Conventions | pass — models faked, the cap read from `settings`, layers respected |
| 6 | Numbers in prose | pass — F1 fixed |
| 7 | Documentation | pass — `README.md`, `CLAUDE.md` and `.env.example` don't describe the worker's thinking, and what they say is still true |
| 8 | Guardrails and hygiene | pass — no new dependency, no lint suppression; the only keys in the diff are fakes |
| 9 | Repository footguns | pass — the real payload is built offline, and `stop_reason` reaches `response_metadata` through `ChatAnthropic` |
| 10 | Architecture | pass — `make_model` still owns how a model is built (principle 4), and the core knows nothing of models (principle 1) |

**Tier:** Attested, set by the path table (`src/**` outside the Reviewed list, plus tests). `review_tier` is empty and there is no HIGH or CRITICAL finding.

**The tests prove the behaviour; they don't merely pass** (round 1). With the branch's `test_nodes.py` and `test_baseline.py` on `main`'s source, 6 tests fail and 170 pass. The six are the renamed worker guard (`KeyError: 'thinking'`), `test_a_reply_cut_off_twice_says_so`, the three cut-off shapes and the real-model-class test. The other new tests pass on `main` because they pin behaviour that must not change.

**Only the worker's request changed** (round 1). I built the payloads on `main` and on the branch for the planner, worker, reader, synthesiser, and the baseline with both models, forced and unforced. The only difference is the worker's added `thinking` block.

**Numbers on the current base:**
- The worst case still holds: 2 × 1,024 output tokens per worker, 10,240 for five workers, 5.1% of 200,000. `ATTEMPTS` is still 2, and `src/` has no `max_model_calls`.
- `baseline.py` went from 494 to 499 lines, under the limit of 500. `nodes.py` went from 352 to 374; Progress says 373, which was right before F1's comment took one more line.
- In round 1, a trial merge on copies with §17's branch as it then was gave no conflicts in either file, with `baseline.py` at 495 lines.

## Type check

```
type-check: FAIL (intent 20, fix)
  error: A live check is owed and not recorded. Do the steps in intents/20-worker-reply-missing-fields/review.md → ## Live check, then set live_checked: <stamp> in intents/20-worker-reply-missing-fields/metadata.yml.
  note:  4 file(s), 148 line(s) changed outside intents/.
```
Exit 1. The owed live check is its only error. Round 1 was a PASS, before a report on the branch owed the check.

## Mutants

Carried over from round 1 (`c4f94b2`), not re-run. The parsed syntax trees of `nodes.py`, `baseline.py`, `test_nodes.py` and `test_baseline.py` are equal at `c4f94b2` and `d509d87`, so the same code was tested.

In round 1 each mutant ran first against `test_nodes.py` and `test_baseline.py`, stopping at the first failure. Survivors then ran against the full suite. "Killed by" names that first failure.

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

## Verified myself vs. taken on trust

**Ran myself this round, at `d509d87`:**
- `git diff c4f94b2..HEAD`: outside the intent's folder, only the comment in `nodes.py`. The syntax-tree comparison: equal for all four files.
- `ruff check` clean; `ruff format --check`, 167 files; `mypy`, 43 files; all exit 0.
- `tests/test_nodes.py` and `tests/test_baseline.py`: 176 passed.
- `npm run check:intent`: above. `npm run sdlc:scan -- --sample-due auto --exclude 20`: `sampled: no`.
- The stub script as reformatted in `review.md`: same syntax tree as round 1's, so its meaning did not change. I extracted it and ran it in both modes; it printed what live-check step 1 says.
- A scratch file with this report's two Python blocks passes `ruff format --check`.
- `git status --short` is clean, and I committed and pushed nothing.

**Ran myself in round 1, at `c4f94b2`, and carried over:**
- The branch's tests on `main`'s source, the payload comparison, the 26 mutants and the trial merge with §17.
- The library code the plan cites (langchain-anthropic 1.9.0): `disabled` is refused for Sonnet 5.5, with no check for Haiku 5.5.

**Not run by me this round:**
- Full `pytest` suite: Coordinator's run, see below.
- Kit tests: Coordinator's run, see below.

**Taken on trust:**
- The Langfuse trace figures, and that the API accepts `disabled` on Haiku 5.5.
- The implementer's own run of 13 mutants; I ran my own set instead.
- The approvals quoted in `metadata.yml`.

**Coordinator, re-run**, at `d509d87` on 2026-12-22:
- **Coordinator, re-run:** verify, in parts: `ruff check` clean; `ruff format --check`, 167 files; `mypy`, 43 files; full `pytest`, 972 passed; kit tests, 679 of 679 passed (`deliver.test.mjs` split by suite).
- **Coordinator, re-run:** `npm run check:intent`: FAIL only for the owed live check, 4 files, 148 lines. Matches.
- **Coordinator:** the surviving mutants M13 and M26 were re-run in round 1 at `c4f94b2` (both survived). Since then only a comment changed (`git show 216f8b1`), so they were not run again.

## KonMari check

`konmari.md` (`96148ff`): `outcome: nothing to tidy`. No tidy-up commit was made; only the record was added.

- **Coordinator, re-run**, at `96148ff`: verify, in parts: `ruff check`, `ruff format --check` and `mypy` clean; `pytest`, 972 passed; kit tests, 679 of 679 passed. The same counts as the review's, no new warnings.
- **Coordinator, re-run:** `npm run check:intent`: FAIL only for the owed live check.
- Killed mutants to re-apply: none, as no file they target changed (`git diff 78e46dd 96148ff` holds only `konmari.md`).
- Size ceilings: `scripts/size-baseline.json` unchanged.
- Reviewer's read of the KonMari commits: not needed, as there are none.
