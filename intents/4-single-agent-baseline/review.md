<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §4 review — The single-agent baseline: mediathek ask answers with one tool-calling agent

verdict: escalate
tier: reviewed
reviewed-commit: 9945bdcc00177339bdd2694e4ebd34c214c50bcb
round: 6
sampled: no
run: manual
live-check: owed

**Why this tier.** The path input sets it, and the other two inputs agree.
- **Paths:** across the branch, `src/mediathek/prompts/baseline.md`,
  `prompts/baseline_tools.md`, `config.py` and `.env.example` are Reviewed by
  path. This round's own diff touches `baseline.py` (Attested by path, and a
  runtime path) plus `spec.md` and `plan.md`.
- **Metadata:** `review_tier: reviewed`.
- **This round's findings:** none is CRITICAL or HIGH.

**Why this verdict.**
- No finding needs rework or a decision. The tier is Reviewed, so the
  verdict is `escalate`, and the owner reads the diff.
- **Scope (4edbd79..9945bdc):**
  - c12a21a and b99d47c: KonMari tidy-ups, already checked in round 5.
  - f2af152 and 1730a69: `konmari.md` and `review.md`.
  - 986292b: spec B7 amended on the owner's yes ("yes to the B7
    amendment"), plus a Progress note below the marker in `plan.md`.
  - 9945bdc: `temperature=0` removed from `make_model`
    (`src/mediathek/baseline.py:269-275`), and the test now asserts
    `model.temperature is None` (`tests/test_baseline.py:534`).
- **Why a new round was needed.** The owner's live check on 1730a69 failed at
  its first question: langchain-anthropic refuses a non-default `temperature`
  for `claude-sonnet-5-5`. 986292b and 9945bdc touch `spec.md`, `plan.md` and
  `src/`, so under REVIEW-POLICY "Merging" rule 1 they would block a merge if
  `reviewed-commit` stayed at 4edbd79. This round moves it to 9945bdc.
- **The run.** The owner's by-hand continuation ("review 4"), so
  `run: manual`. `auto_round: 3` and `auto_stopped` stay as history.

**Sampling.** `npm run sdlc:scan -- --sample-due manual --exclude 4` printed
`sample-due manual: nth attested manual change = 1, every 5, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct, and
`live_checked:` is empty.

**Main.** main is at 0ae79c6. `git merge-tree --write-tree main HEAD` exited
0, so the merge is clean.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The code change is exactly the amended B7: one kwarg removed and one assertion changed. The Progress note records that the plan's `make_model` step is superseded. See L5. |
| 2 | Type check | pass. It fails only on the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | pass. `make_model` passes `model`, `max_tokens`, `timeout`, `max_retries` and `api_key`, and nothing else. The payload built offline for `strong` and `cheap`, plain and with `bind_tools(..., tool_choice="answer")`, has no `temperature`, top-level or in `extra_body`. |
| 4 | Tests prove the behaviour | pass. All five temperature mutants are killed, and so are 2 re-checked KonMari mutants. See L6 for a gap outside the changed lines. |
| 5 | Conventions | pass. No model call or network in tests, and no new config value. |
| 6 | Numbers in prose | pass. "484 passed" reproduced. The Progress note quotes no numbers. |
| 7 | Documentation | pass. Nothing in README, CLAUDE.md, docs, `.env.example` or `config.py` mentions temperature. |
| 8 | Guardrails and hygiene | pass. ruff, format and mypy are green, with no new dependency and no secret in the diff. |
| 9 | Repository-specific footguns | pass. L6 proposes a candidate entry. |
| 10 | Architecture | pass. `size:baseline` prints `{}`, and `baseline.py` is 470 lines. The KonMari commits don't interact with the amendment. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 4, feature)
  error: A live check is owed and not recorded. Do the steps in intents/4-single-agent-baseline/review.md → ## Live check, then set live_checked: <date> in intents/4-single-agent-baseline/metadata.yml.
  note:  22 file(s), 3055 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check (rule 3 exception), which is the
owner's to clear.

## Findings

There are no CRITICAL, HIGH or MEDIUM findings.

**Worth a look (none needs rework):**
- **LOW L5** `plan.md:239` still says `ChatAnthropic(model=…, temperature=0,
  …)`, and `:47` still frames temperature as a possible stop. Both are above
  the Progress marker. The new Progress entry says explicitly that "The
  `temperature=0` in the `make_model` step above is superseded", which is the
  repo's established way of recording a divergence. An inline pointer at :239
  would be an edit above the marker, so it is the owner's call.
- **LOW L6** `tests/test_baseline.py:534` checks the `ChatAnthropic`
  attribute, not the request the provider library builds.
  - It kills every temperature mutant. But the class of bug the live check hit
    is langchain-anthropic 1.9.0 rejecting a sampling parameter for
    `claude-sonnet-5-5` (`chat_models.py:2102-2121`), which also covers
    `top_p != 1`, any `top_k`, and `thinking={"type":"disabled"}`.
  - Probe mutant X-topp (`model_kwargs={"top_p": 0.5}` added to `make_model`,
    a line this diff doesn't change) survives the full suite.
  - Suggested fix: one offline test that builds
    `make_model(settings, "strong")._get_request_payload([HumanMessage("hi")])`
    with the default `model_strong`, plain and through
    `bind_tools(..., tool_choice="answer")`, and asserts no `ValueError` and no
    `"temperature"`. That would have caught the live-check failure in the
    suite. It could also become a pass-9 footgun entry; editing
    REVIEW-POLICY.md is the owner's call.
- **LOW L7, the owner should know:** the eval loses reproducibility. With no
  temperature, both models sample at the API default (1.0). Before the
  amendment, `claude-haiku-5-5` would have accepted 0: the library raises only
  for the sonnet-5-5 and fable/mythos prefixes. The amendment says "for both"
  deliberately. The baseline-vs-multi-agent comparison (§5's eval and later
  intents) should plan for run-to-run variance (repeats per question). This is
  not a defect in §4.
- **Cross-intent, not §4:** branch `exp/6-tagger-distillation` sets
  `temperature=0` in `experiments/tagger/label.py:136`. It fails the same way
  only if its teacher is a `claude-sonnet-5-5`-prefixed model.

**Carried from round 5 (the owner's, above the marker):** L3 stale size
estimates (`baseline.py` is 470 lines against "under roughly 350"), L4
bare-domain links, and the AC11 wording slip.

**Mutants carried from rounds 4 and 5:** B-overflow, L02, G-pend and H-hdr
survive but are equivalent; P10 (prompt prose) is for the diff read. None is
on a line this round changed.

## Mutants this round

Each was applied by exact byte replacement (count asserted == 1) after a
backup copy, the full suite ran (`uv run pytest -q -x -p no:cacheprovider`),
and the file was restored by copy.

| Name | Target | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| T0 | `baseline.py:271` (`make_model` kwargs) | `temperature=0,` re-added | KILLED | `test_make_model_builds_the_configured_chat_model[strong-claude-sonnet-5-5]` |
| T00 | `baseline.py:271` | `temperature=0.0,` | KILLED | same |
| T1 | `baseline.py:271` | `temperature=1,` (explicit default) | KILLED | same |
| T05 | `baseline.py:271` | `temperature=0.5,` | KILLED | same |
| TCHEAP | `baseline.py:271` | `temperature=None if which == "strong" else 0,` | KILLED | `test_make_model_builds_the_configured_chat_model[cheap-claude-haiku-5-5]` |
| K-cut | `baseline.py:221` (`_client_error`) | `[:_ERROR_MAX]` dropped | KILLED | `test_long_tool_errors_are_cut` |
| K-inv | `baseline.py:216` (`_invalid_arguments`) | `_problems(error)` → `str(error)` | KILLED | `test_the_loop_names_the_bad_field_in_an_invalid_arguments_error` |
| X-topp (probe, unchanged line) | `baseline.py:271` | `model_kwargs={"top_p": 0.5},` added | SURVIVED (484 passed) | none; see L6 |

No mutant on a changed line survived.

## Not checked

- **Whether the Anthropic API itself refuses temperature 0 for Sonnet 5.5.**
  The owner's error is raised client-side by langchain-anthropic 1.9.0
  (`chat_models.py:2116-2121`), before any request.
- **Real `ChatAnthropic` behaviour on the live API:** the forced
  `tool_choice="answer"` on `claude-sonnet-5-5` (the payload builds offline,
  but the API's acceptance is unverified), `usage_metadata` keys, retries, and
  tool_use/tool_result pairing.
- **Answer quality and variance at the default temperature:** the unsupported
  rate, the language, quotes from subtitles, run-to-run differences.
- **The chars ÷ 3 token estimate on real German text.**
- **Real Langfuse nesting, and the UTF-8 reconfigure on a real Windows pipe.**
  Steps 2–4 of the live check never ran.
- **The prompt files' wording and injection resistance:** for the owner's
  diff read; this round did not change them.
- **Not re-run:** the round-4 survivors, the N0x link set and B75n/m. No
  source on their lines changed.

## Live check

- **Why it is owed:**
  - Rule 1: `baseline.py` (changed this round) and `cli.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` acceptance of the request (the very thing
    that failed on 1730a69), the token estimate, Langfuse nesting, and
    redirected output on Windows.
- **Run it in full, from Setup.** The run on 1730a69 failed at the first
  question, so steps 2–4 never ran and none of it counts.
- **When:** on 9945bdc, or on the head after this `review.md` is committed.
  Only `review.md` and `metadata.yml` may change after 9945bdc. This
  supersedes round 5's "The live check runs on f2af152".
- **Setup:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`,
     make sure `.env` holds `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and
     `LANGFUSE_SECRET_KEY`, and `LANGFUSE_HOST` if not the default.
  2. Run `uv run mediathek config`. You should see `model_strong:
     claude-sonnet-5-5`, `model_cheap: claude-haiku-5-5`,
     `anthropic_api_key: set` and `tracing: on`.
- **Step 1: three questions (AC12),** on the default (strong) model. Run
  `uv run mediathek ask "<a simple lookup>"`, then a breadth question, then
  one with little coverage. Use your own questions, not eval questions.
  - **New with the amendment:** the first run must get past the first model
    call. A `ValueError` naming `temperature`, `top_p`, `top_k` or `thinking`
    means stop: the check failed again.
  - You should see:
    - the question, then `## <label>` groups (a bare `## ` means an empty
      label);
    - items as `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary`, with a real
      broadcaster link indented under each;
    - a `[hh:mm:ss] "…"` quote under an item in at least one answer. A quote
      without an item prints under `Other quotes:`, with its title and link;
    - `Open questions:` only when there are any;
    - then `complete` or `partial: <reason>`, the stats line, optionally
      `n unsupported claims dropped`, and last `Prototype on public
      film-list data (MediathekViewWeb); not a ZDF system.`;
    - no traceback;
    - `<in>+<out>` under 200,000;
    - no link in a summary, a label or an open question.
- **Step 1b (new with the amendment, which also changed the cheap model's
  settings).** Run `uv run mediathek ask "<the simple lookup again>" --model
  cheap`. You should see the same layout, the stats line naming
  `claude-haiku-5-5`, and no traceback.
- **Step 2: Langfuse.** You should see 4 traces named `mediathek-baseline`
  (3 from step 1 and 1 from step 1b). Each has the question as input, with the
  model and `search`/`subtitles` calls nested under it.
- **Step 3: `--json` to a file.**
  1. Run `uv run mediathek ask "<a question whose sources have umlauts>"
     --json > out.json`.
  2. Run `uv run python -c "import json; d=json.load(open('out.json',
     encoding='utf-8')); print(sorted(d), d['answer']['complete'])"`.
  3. You should see no `UnicodeEncodeError`, then `['answer', 'stats']`
     followed by `True` or `False`.
  4. Delete `out.json` afterwards.
- **Step 4: the blank key.**
  - In Git Bash: `ANTHROPIC_API_KEY= uv run mediathek ask "x"; echo "exit $?"`.
  - In PowerShell: comment out the key in `.env`, run `uv run mediathek ask
    "x"; echo "exit $LASTEXITCODE"`, then restore the key.
  - You should see `ask failed: ANTHROPIC_API_KEY is not set (see
    .env.example)`, then `exit 1`, and no new Langfuse trace.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 9945bdc):
- `npm run verify` exited 0 with pytest 484 passed. This matches.
- `npm run check:intent`: FAIL only on the owed live check, with 22 files and
  3055 lines. This matches.
- Mutants, each applied by byte replacement after a backup copy, run against
  the full `uv run pytest -q -x`, and restored by copy:
  - T0 KILLED by `test_make_model_builds_the_configured_chat_model[strong-claude-sonnet-5-5]`;
  - T1 KILLED by the same test;
  - TCHEAP KILLED by `test_make_model_builds_the_configured_chat_model[cheap-claude-haiku-5-5]`;
  - K-cut KILLED by `test_long_tool_errors_are_cut`;
  - K-inv KILLED by `test_the_loop_names_the_bad_field_in_an_invalid_arguments_error`;
  - X-topp SURVIVED (484 passed).

  All match the reviewer.
- Offline: `ChatAnthropic(model="claude-sonnet-5-5", …)` without a
  temperature has `temperature None`, and its request payload has only
  `max_tokens`, `messages` and `model`. This matches.
- `git status --short` was clean afterwards.

**Reviewer, ran itself (at 9945bdc):**
- `verify`, `check:intent`, `git merge-tree --write-tree main HEAD` (exit 0),
  `sdlc:scan` (`sampled: no`), `size:baseline` (`{}`);
- a line-by-line read of `git diff 4edbd79..HEAD` on `src`, `tests`,
  `spec.md` and `plan.md`;
- a grep for `temperature` across the worktree: only `plan.md` (47, 239, 435,
  and the new note), `review.md` history, `spec.md` (amended) and
  `tests/test_baseline.py:534`;
- an offline payload probe for both models, plain and with
  `bind_tools(tool_choice="answer")`: no `temperature`. `temperature=0` on
  `claude-sonnet-5-5` raises exactly the owner's `ValueError`, and on
  `claude-haiku-5-5` it is moved into `extra_body` rather than refused;
- all mutants in the table, each restore confirmed with `cmp`;
- `uv run mediathek config` and `uv run mediathek ask --help`, with no
  network or model call.

**Taken on trust:**
- that Anthropic's API (not just langchain-anthropic) rejects non-default
  temperature for Sonnet 5.5;
- that the owner's failure on 1730a69 happened as described (the library
  code reproduces the message exactly);
- round 5's KonMari read and the round-4 survivor classifications. No line
  they target changed, except K-cut and K-inv, which were re-run.

## KonMari check

**A later run** (base af44327, covering 1730a69..af44327: 986292b, 9945bdc
and this review): **nothing to tidy**, so it made no commit, and `konmari.md`
keeps the first run's record (`outcome: kept`, base 3f23ae3).
- **What it looked at:** the removed `temperature=0,` in `make_model` leaves
  nothing dead behind (no constant, import or helper used only by it); the
  changed assertion in `tests/test_baseline.py:534` is in its final form; the
  spec, plan and review changes are outside its reach.
- **Its `npm run verify`** at af44327: kit tests 375/375, ruff "All checks
  passed!", 76 files formatted, mypy no issues in 24 source files, pytest 484
  passed.
- **Coordinator, re-run:** HEAD is still af44327 and `git status --short` is
  clean. No tidy-up commit means no step-3 mutant re-run and no reviewer read
  are due. The verify numbers match round 6's re-run.
- **Proposed refactor intents:** none.

# Round 5 (history)

- verdict: escalate
- tier: reviewed
- reviewed-commit: 4edbd793d09585621cec577dc9c647e6f4da4b28
- round: 5
- sampled: no
- run: manual
- live-check: owed

**Why this tier.** The path input sets it, and the other two inputs agree:
- **Paths:** the branch touches `src/mediathek/prompts/baseline.md` and
  `prompts/baseline_tools.md`, `config.py` and `.env.example`, all Reviewed
  by path.
- **Metadata:** `review_tier: reviewed`.
- **This round:** no CRITICAL or HIGH finding.

**Why this verdict.**
- **Round 4's L1 is resolved:** B-probcut is killed by the new test.
- **Nothing needs rework or a decision.** The tier is Reviewed, so the
  verdict is `escalate`, and the owner reads the diff.
- **The scope since round 4 (3ef38d1 → 4edbd79):**
  - `tests/test_baseline.py`, 13 lines added;
  - `plan.md`, below the Progress marker;
  - `review.md`.

  No file under `src/` changed.
- **The run.** This is the owner's by-hand continuation, so `run: manual`.

**Sampling.** `npm run sdlc:scan -- --sample-due manual --exclude 4` printed
`nth attested manual change = 1, every 5, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.
`auto_round: 3` and `auto_stopped: out of rounds, …` stay as history.

**Main has moved** to 0ae79c6, with the OUTLINE rename and the §5 and §6
intent folders. `git merge-tree --write-tree main HEAD` exits 0, so the merge
is clean.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. One test, plus Progress below the marker: the rework round 4 asked for. |
| 2 | Type check | pass. It fails only on the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | pass. No source changed, so round 4's line-by-line read of B1–B13 holds. |
| 4 | Tests prove the behaviour | pass. B-probcut is KILLED by exactly the new test, which asserts `== 300` through the loop. |
| 5 | Conventions | pass. The test uses the scripted fake model and the mocked client. |
| 6 | Numbers in prose | pass for the new prose ("484 pass (483 before)", "10 invalid groups"). L3 is carried as the owner's. |
| 7 | Documentation | pass. Nothing the docs describe changed. |
| 8 | Guardrails and hygiene | pass. |
| 9 | Repository-specific footguns | pass. No source changed. |
| 10 | Architecture | pass. `size:baseline` prints `{}`. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 4, feature)
  error: A live check is owed and not recorded. Do the steps in intents/4-single-agent-baseline/review.md → ## Live check, then set live_checked: <date> in intents/4-single-agent-baseline/metadata.yml.
  note:  22 file(s), 3046 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check, which is the owner's to clear.

## Findings

There are no CRITICAL, HIGH, MEDIUM or LOW findings this round.

**Round 4's L1 is resolved** by `tests/test_baseline.py:1078-1088`,
`test_the_problems_in_an_invalid_answer_reply_are_cut_at_300_characters`.
- The test sends an `answer` call with 10 invalid groups through the loop.
- It reads the `invalid_answer` message that went back to the model.
- It asserts that the problems text between the prefix and the reminder is
  exactly 300 characters. Uncut, that text is 1,468 characters.

**Still open, worth a look (the owner's, above the Progress marker):**
- **L3: stale size estimates.**
  - The plan says `baseline.py` lands under roughly 350 lines; it is 461.
  - The plan says `cli.py` grows by about 80; it grew by 98.
  - The spec says the loop is about 80 lines; it is about 149.
- **L4: bare-domain links pass,** as amended B2 allows.
- **An AC11 wording slip.** AC11 says `baseline` imports `api`, `state`,
  `config` and `tracing` "only". It also imports `search` and `subtitles`,
  which the intent and plan allow.

**Mutants.**
- **Killed this round:** B-probcut, at `baseline.py:211`.
- **Survivors carried from round 4:** B-overflow, L02, G-pend and H-hdr
  (equivalent), and P10 (prompt prose, for the diff read). No source has
  changed since.

**What the owner's diff read should focus on:**
- **`src/mediathek/prompts/baseline.md`** (18 lines): the untrusted-data
  paragraph, the honesty line, "never supply links", the quote instructions,
  and "answer in the question's language".
- **`src/mediathek/prompts/baseline_tools.md`:** every text the model reads,
  including the B4 error texts. P10's hint is pure wording.
- **The tool-result layout that lives in code** by decision a
  (`baseline.py:132`, `:139-153`, `:194`, `:382`).
- **`config.py`'s three new limits** and `.env.example`.

## Not checked

- **Real `ChatAnthropic` behaviour:**
  - `temperature=0`;
  - the forced `tool_choice`;
  - the `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid answer or a
    `not_run` reply.
- **The chars ÷ 3 estimate on real German text.** It decides whether the
  200,000 budget holds.
- **Real Langfuse nesting.**
- **Answer quality:**
  - the unsupported rate;
  - the language;
  - how often a bare `## ` appears;
  - whether the model quotes from the subtitles.
- **The UTF-8 reconfigure on a real Windows pipe.**
- **The prompt files' wording, and their resistance to injection.** These
  are for the owner's diff read and for step 3.5.
- **Not probed:** lone surrogates, format characters and full-width
  `ｈｔｔｐ`.
- **Not re-run:**
  - the N0x link-removal set and B75n/m (unchanged since round 2, and
    sampled);
  - the round-4 survivors (no source change).

## Live check

- **Why it is owed:**
  - Rule 1: `cli.py` and `baseline.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, the token estimate, Langfuse
    nesting, and real redirected output on Windows.
- **When:** on 4edbd79, or on the KonMari head if a tidy-up lands after it.
- **Setup:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`,
     put `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and
     `LANGFUSE_SECRET_KEY` (and `LANGFUSE_HOST` if not the default) in
     `.env`.
  2. Run `uv run mediathek config`. You should see
     `anthropic_api_key: set` and `tracing: on`.
- **Step 1: three questions (AC12).** Run `uv run mediathek ask "<a simple lookup>"`,
  then a breadth question, then one with little coverage. Use your own
  questions, not eval questions. You should see:
  - the question, then `## <label>` groups (a bare `## ` means an empty
    label);
  - items as `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary`, with a real
    broadcaster link indented under each;
  - a `[hh:mm:ss] "…"` quote under an item in at least one answer. A quote
    without an item prints under `Other quotes:`, with its title and link.
  - `Open questions:` only when there are any;
  - then `complete` or `partial: <reason>`, the stats line, optionally
    `n unsupported claims dropped`, and last
    `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`;
  - no traceback;
  - `<in>+<out>` under 200,000;
  - no link in a summary, a label or an open question.
- **Step 2: Langfuse.** You should see 3 traces named `mediathek-baseline`,
  each with the question as input and the model and `search`/`subtitles`
  calls nested under it.
- **Step 3: `--json` to a file.**
  1. Run `uv run mediathek ask "<a question whose sources have umlauts>" --json > out.json`.
  2. Then run `uv run python -c "import json; d=json.load(open('out.json', encoding='utf-8')); print(sorted(d), d['answer']['complete'])"`.
  3. You should see no `UnicodeEncodeError`, then `['answer', 'stats']`
     followed by `True` or `False`.
  4. Delete `out.json` afterwards.
- **Step 4: the blank key.**
  - In Git Bash, run `ANTHROPIC_API_KEY= uv run mediathek ask "x"; echo "exit $?"`.
  - In PowerShell, comment out the key in `.env`, run
    `uv run mediathek ask "x"; echo "exit $LASTEXITCODE"`, then restore the
    key.
  - You should see `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`,
    then `exit 1`, and no new Langfuse trace.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 4edbd79):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "75 files already formatted", mypy "no issues found in 24 source files",
  and pytest 484 passed. This matches.
- `npm run check:intent`: FAIL only on the owed live check, with 22 files
  and 3046 lines. This matches.
- `git diff 3ef38d1 HEAD --stat` lists only `plan.md`, `review.md` and
  `tests/test_baseline.py`. This matches.
- **B-probcut** was re-applied by byte replacement, run against the full
  `uv run pytest -q -x`, and restored by copy. It was KILLED by
  `test_the_problems_in_an_invalid_answer_reply_are_cut_at_300_characters`,
  which matches.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `verify`, `check:intent`, `sdlc:scan` (`sampled: no`), `size:baseline`
  (`{}`), and `git merge-tree` against main 0ae79c6 (exit 0);
- B-probcut, against the full suite without `-x`: 1 failed and 483 passed;
- the restore, checked with `cmp`.

**Taken on trust:**
- the round-4 survivor classifications and regression sample (no source
  change since);
- that `tool_choice="answer"` and `temperature=0` work on the live API;
- that Langfuse renders one trace per root chain.

## KonMari check

**The record:** `konmari.md`, at f2af152, says `outcome: kept` and
`base: 3f23ae3`.
- **The tidy-ups,** both in `src/mediathek/baseline.py`:
  - c12a21a adds `_invalid_arguments(error)` for the two invalid-arguments
    replies;
  - b99d47c adds `_client_error(name, error)` for the two cut client-error
    texts.
- **Proposed refactor intents** (not done):
  - one core home for the `loc: msg` formatter shared with
    `cli._describe`;
  - merging the overlapping latency tests and unknown-tool tests.

**Coordinator, re-run** (in the worktree at f2af152):
- **`npm run verify`** exited 0: kit tests 375/375, ruff "All checks
  passed!", "76 files already formatted" (+1 for `konmari.md`), mypy "no
  issues found in 24 source files", and pytest 484 passed.
  - The test count is unchanged (484), and there are still no lint warnings.
- **`npm run check:intent`** fails only on the owed live check, with 22 files
  and 3056 lines.
- **`npm run size:baseline`** printed `{}`. No ceiling moved, and
  `baseline.py` is 471 lines.
- **Every killed mutant whose target line moved** was re-applied to the new
  line by byte replacement, run against the full `uv run pytest -q -x`, and
  restored by copy. All are still KILLED:
  - R02k (`:161` call replaced by `.format(problems="")`):
    `test_the_search_tool_names_the_bad_field_in_an_invalid_arguments_error`;
  - R19k (the literal text in `_invalid_arguments`):
    `test_the_fixed_search_texts_are_loaded`;
  - R20k (`problems=""` in `_invalid_arguments`):
    `test_the_loop_names_the_bad_field_in_an_invalid_arguments_error`;
  - R21k (`wrap_result("search", …)` at `:396`):
    `test_invalid_subtitles_arguments_are_framed_as_subtitles`;
  - R06k (cut dropped in `_client_error`) and R05k (`detail=""`):
    `test_long_tool_errors_are_cut`;
  - R04k and R11k (the literal texts put back at `:168` and `:189`):
    `test_the_fixed_search_texts_are_loaded` and
    `test_the_fixed_subtitles_texts_are_loaded`;
  - R13k (the wrong key at `:189`): `test_long_tool_errors_are_cut`;
  - B-probcut (`:211`, did not move):
    `test_the_problems_in_an_invalid_answer_reply_are_cut_at_300_characters`;
  - N41 (`:392`): `test_an_unknown_tool_name_is_never_echoed_into_the_frame`.
- `git status --short` was clean afterwards.

**The reviewer's read of the KonMari commits only** (3f23ae3..f2af152):
**pass**.
- **Within reach.** Only `baseline.py` (+14/-4) and `konmari.md` changed.
  Every changed line is one of the duplicates review.md named, and no
  ceiling applies.
- **No behaviour change.** Each old and new expression is identical: the
  TEXTS keys, the `problems=` and `detail=` keywords, the slice after
  `format`, the `wrap_result` name, and the order of the exception
  branches.
- **Nothing else touched:** no test, dependency, suppression, spec, plan,
  gate, `auto_*` field or `konmari:`.
- **Record format and commit layout are correct,** and the hashes match.
- **The helpers match their neighbours** in name, placement (beside
  `_problems`) and docstrings (architecture principles 4 and 5).

`reviewed-commit` stays at 4edbd79. The live check runs on f2af152.

# Round 4 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: 3ef38d1a3610417adb23bd589d8205a8ff47b1c5
- round: 4
- sampled: no
- run: manual
- live-check: owed

**Why this tier.** The path input sets it, and the other two inputs agree:
- **Paths:** the branch touches `src/mediathek/prompts/baseline.md` and
  `prompts/baseline_tools.md`, `config.py` and `.env.example`, all Reviewed
  by path.
- **Metadata:** `review_tier: reviewed`.
- **This round:** it has no CRITICAL or HIGH finding.

**Why this verdict.**
- **Needs rework (mechanical, a test only):** L1, the cap on the
  validation-problems text is untested.
- **Nothing needs a decision.** Once L1 is fixed and nothing else turns up,
  the next round is `escalate`: the tier is Reviewed, so the owner reads
  the diff.
- **Round 3's findings are all resolved.**
- **The run.** This is the owner's by-hand continuation after `/auto` ran
  out of rounds ("a, then review, konmari, then stop for the live check"),
  so `run: manual`.

**Sampling.** `npm run sdlc:scan -- --sample-due manual --exclude 4`
printed `nth attested manual change = 1, every 5, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.
`auto_round: 3` and `auto_stopped: out of rounds, …` stay as history.

**Main has moved** to 31a40e9 and later: the OUTLINE.md rename, and the §5 and
§6 intent folders. `git merge-tree --write-tree main HEAD` exits 0, so the
merge is clean.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. Since e35dd60: the spec amendment a1a4bfe (the owner's decision), four tests and one comment (c660b2e), and Progress below the marker (3ef38d1). The whole branch touches the modules the plan names. |
| 2 | Type check | pass. It fails only on the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | pass. B1–B13 were re-read against the code line by line, and the a1a4bfe amendment matches the code. |
| 4 | Tests prove the behaviour | findings (1): L1. 88 mutants: 81 killed, 7 survived. One survivor is real (B-probcut), four are equivalent (L02, G-pend, H-hdr, B-overflow), and one is prompt prose (P10). |
| 5 | Conventions | pass. No model or network call in the suite, prompts only in `prompts/`, and model names only from `config`. |
| 6 | Numbers in prose | Carried: L3, the owner's. Progress's "483 pass (479 before)" matches. |
| 7 | Documentation | pass: README, .env.example, CLAUDE.md, PROGRESS.md and docs/specs/README.md. |
| 8 | Guardrails and hygiene | pass. No new dependency, no cap raised, and only sentinel keys. Untrusted text reaches no shell, eval, SQL or HTML. |
| 9 | Repository-specific footguns | pass. Defusing runs on the exact string sent. The `OverflowError` catch is unreachable but harmless. |
| 10 | Architecture | pass. The layers hold, and `state.py` is pure. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 4, feature)
  error: A live check is owed and not recorded. Do the steps in intents/4-single-agent-baseline/review.md → ## Live check, then set live_checked: <date> in intents/4-single-agent-baseline/metadata.yml.
  note:  22 file(s), 3033 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check, which is the owner's to clear.

## Findings

### LOW

- **LOW (L1)** `src/mediathek/baseline.py:208-211` (`_problems`,
  `)[:_ERROR_MAX]`). **The 300-character cap on the validation-problems text
  is untested.**
  - **It is reachable.** A draft with 10 bad groups gives 1,468 characters,
    which the cap cuts to 300.
  - **What the cap guards.** The text goes back to the model in
    `invalid_arguments` and `invalid_answer`, and it counts toward the token
    estimate.
  - **Mutant B-probcut** (`)[:_ERROR_MAX]` → `)`) survives all 483 tests.
  - **Needs rework (a test only):** send an `answer` call whose draft has
    many invalid entries, for example 10 groups
    `{"label": 1, "items": [{"hit_id": 1}]}`. Assert that the text inside
    `error: invalid answer (…)` is exactly 300 characters.

- **Still open, worth a look (the owner's, above the Progress marker):**
  - **L3: stale size estimates.**
    - The plan says `baseline.py` lands under roughly 350 lines; it is 461.
    - The plan says `cli.py` grows by about 80; it grew by 98.
    - The spec says the loop is about 80 lines; it is about 149.
  - **L4: bare-domain links.** `evil.example/x` passes, as amended B2
    allows.
  - **New: an AC11 wording slip.** AC11 says `baseline` imports "`api`,
    `state`, `config` and `tracing` only". It also imports `search` and
    `subtitles`, which the intent and the plan allow.

**Survivors** (exact old → new):

| Mutant | File:line | Old | New | Kind |
| --- | --- | --- | --- | --- |
| B-probcut | baseline.py:211 | `    )[:_ERROR_MAX]` (end of `_problems`) | `    )` | **real: L1** |
| B-overflow | baseline.py:162 | `except (ValueError, OverflowError):` | `except ValueError:` | equivalent: `date.fromisoformat` raises only `ValueError` (probed) |
| P10 | baseline_tools.md:51 | `error: unknown hit id (use an id from a search result of this run)` | `error: unknown hit id` | prompt prose: for the diff read |
| L02 | baseline.py:103 | the `re.sub(r"<!--.*?-->", …)` line | removed | equivalent |
| G-pend | baseline.py:391 | `self.state.pending_chars += sum(` | `= sum(` | equivalent |
| H-hdr | baseline_tools.md:3 | the header comment | with `{zz} ## bogus` planted | equivalent: the comment is stripped before parsing |

**Round-3 survivors re-applied on 3ef38d1.** All are KILLED:
- R02 by `test_the_search_tool_names_the_bad_field_in_an_invalid_arguments_error`;
- R19 by `test_invalid_arguments_text_is_loaded_on_the_loop_path`;
- R20 by `test_the_loop_names_the_bad_field_in_an_invalid_arguments_error`;
- R21 by `test_invalid_subtitles_arguments_are_framed_as_subtitles`.

**Whole-branch regression sample.** 78 mutants were KILLED:
- 20 in `state.py`;
- 38 in `baseline.py`;
- 15 in `cli.py`;
- 5 in `config.py`.

The reviewer's report lists each mutant with its killing test. It was
returned to the coordinator in this run and is summarised here.

**The a1a4bfe amendment against the code.** Everything it calls layout is in
code:
- the labels `:144`, `:149` and `:150`;
- the separator `:153`;
- the `…` `:142`;
- the cue prefix `:194`;
- the frame `:132` and its `"unknown"` name `:382`.

The prompt file holds none of these. No text the spec lists as prompt text is
in code.

**What the owner's diff read should focus on:**
- **`src/mediathek/prompts/baseline.md`** (18 lines): the untrusted-data
  paragraph, the honesty line, "never supply links", the quote instructions,
  and "answer in the question's language".
- **`src/mediathek/prompts/baseline_tools.md`:** every text the model reads,
  including the B4 error texts. P10's hint is pure wording.
- **The layout that lives in code** by decision a.
- **`config.py`'s three new limits** and `.env.example`.

**KonMari note (within reach):**
- `TEXTS["invalid_arguments"].format(problems=_problems(error))` repeats at
  `:161` and `:386`.
- `TEXTS[…].format(detail=error)[:_ERROR_MAX]` repeats at `:168` and `:189`.
- `_problems` repeats `cli._describe`'s format. A shared helper would need a
  core home, which is a layering choice.

## Not checked

- **Real `ChatAnthropic` behaviour:**
  - `temperature=0`;
  - the forced `tool_choice`;
  - the `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid answer or a
    `not_run` reply.
- **The chars ÷ 3 estimate on real German text.** It decides whether the
  200,000 budget holds.
- **Real Langfuse nesting.**
- **Answer quality:**
  - the unsupported rate;
  - the language;
  - how often a bare `## ` appears;
  - whether the model quotes from the subtitles.
- **The UTF-8 reconfigure on a real Windows pipe.**
- **The prompt files' wording** and their resistance to injection: the
  owner's diff read, and step 3.5.
- **Not probed:** lone surrogates, format characters and full-width
  `ｈｔｔｐ`.
- **Not re-run:** the N0x link-removal set and B75n/m. They are unchanged
  since round 2, and sampled.

## Live check

- **Why it is owed:**
  - Rule 1: `cli.py` and `baseline.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, the token estimate, Langfuse
    nesting, and real redirected output on Windows.
- **When:** on the final reviewed commit, after the L1 rework.
- **Setup:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`,
     put `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and
     `LANGFUSE_SECRET_KEY` (and `LANGFUSE_HOST` if not the default) in
     `.env`.
  2. Run `uv run mediathek config`. You should see
     `anthropic_api_key: set` and `tracing: on`.
- **Step 1: three questions (AC12).**
  - Run `uv run mediathek ask "<a simple lookup>"`, then a breadth question,
    then one with little coverage. Use your own questions, not eval
    questions.
  - You should see:
    - the question, then `## <label>` groups (a bare `## ` means an empty
      label);
    - items as `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary`, with a real
      broadcaster link indented under each;
    - a `[hh:mm:ss] "…"` quote under an item in at least one answer. A quote
      without an item prints under `Other quotes:`, with its title and link.
    - `Open questions:` only when there are any;
    - then `complete` or `partial: <reason>`, the stats line, optionally
      `n unsupported claims dropped`, and last
      `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`;
    - no traceback;
    - `<in>+<out>` under 200,000;
    - no link in a summary, a label or an open question.
- **Step 2: Langfuse.** You should see 3 traces named `mediathek-baseline`,
  each with the question as input and the model and `search`/`subtitles`
  calls nested under it.
- **Step 3: `--json` to a file.**
  1. Run `uv run mediathek ask "<a question whose sources have umlauts>" --json > out.json`.
  2. Then run `uv run python -c "import json; d=json.load(open('out.json', encoding='utf-8')); print(sorted(d), d['answer']['complete'])"`.
  3. You should see no `UnicodeEncodeError`, then `['answer', 'stats']`
     followed by `True` or `False`.
  4. Delete `out.json` afterwards.
- **Step 4: the blank key.**
  - In Git Bash, run `ANTHROPIC_API_KEY= uv run mediathek ask "x"; echo "exit $?"`.
  - In PowerShell, comment out the key in `.env`, run
    `uv run mediathek ask "x"; echo "exit $LASTEXITCODE"`, then restore the
    key.
  - You should see `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`,
    then `exit 1`, and no new Langfuse trace.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 3ef38d1):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "75 files already formatted", mypy "no issues found in 24 source files",
  pytest 483 passed. This matches.
- `npm run check:intent`: FAIL only on the owed live check, with 22 files
  and 3033 lines. This matches.
- **The survivors:** B-probcut, B-overflow and P10 were re-applied by byte
  replacement against the full `uv run pytest -q -x` and restored by copy.
  All SURVIVED, matching. L02 and G-pend were re-run in round 3 with the
  same result. H-hdr was not re-run.
- **The round-3 kills:** R02, R19, R20 and R21 were re-applied. All are
  KILLED, by the tests named above.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `verify`, `check:intent`, `sdlc:scan` (`sampled: no`), `size:baseline`
  (`{}`) and `git merge-tree` (exit 0);
- 88 mutants, restored by copy with a byte-equality assert;
- probes with no network: `fromisoformat` overflow, and the 1,468 → 300
  characters `_problems` cap;
- line counts;
- `baseline.py`, `state.py`, `cli.py` and both prompt files, read in full.

**Taken on trust:**
- that `tool_choice="answer"` and `temperature=0` work on the live API;
- that Langfuse renders one trace per root chain.

# Round 3 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: e35dd60f6ef1b6656d0a93ed49a615da49a22720
- round: 3
- sampled: no
- run: auto
- live-check: owed

**Why this tier.** The path input sets it, and the other two inputs agree:
- **Paths:** this round changes `src/mediathek/prompts/baseline_tools.md`,
  which is Reviewed by path. The branch also touches `prompts/baseline.md`,
  `config.py` and `.env.example`.
- **Metadata:** `review_tier: reviewed`.
- **This round:** it has a HIGH finding.

**Why this verdict.**
- **Needs rework (mechanical):**
  - H1: the loop's argument-validation error path is unproven; four mutants
    survive.
  - L2: a stale comment in the prompt file.
- **Needs decision (the owner):** L1, the search-line field labels and the
  `<tool_result>` frame are still fixed model-read text in code.
- **The round cap.** This is round 3. A fourth round would pass the `/auto`
  cap, so the auto run stops with `out of rounds`, and the intent
  continues by hand.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 4` printed
`nth attested auto change = 1, every 3, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.

**Main has moved.** `main` is at 5743c7e, the owner's OUTLINE.md rename.
- `git merge-tree --write-tree main HEAD` exits 0, so the merge is clean.
- The branch adds no new `outline.md` reference outside `intents/`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The code changes since 10213c0 are only decisions 1a and 2a plus the round-2 tests. The implementer's `plan.md` edit is below the Progress marker only. |
| 2 | Type check | pass. It fails only on the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | findings (1): L1. Decision 1a is exact. Decision 2a is exact for every text it names. |
| 4 | Tests prove the behaviour | findings (1): H1. 63 mutants: 56 killed, 7 survived. Of the survivors, 2 are equivalent, 1 is prompt prose, and 4 are real. All 7 round-2 survivors are now killed. |
| 5 | Conventions | findings (1): L1 |
| 6 | Numbers in prose | pass. The figures in the test comments and in Progress recompute. |
| 7 | Documentation | findings (1): L2 |
| 8 | Guardrails and hygiene | pass. No new dependency, no secret, no cap raised. |
| 9 | Repository-specific footguns | pass. Every `.format()` template is on a tested path, so a stray `{` in the prompt file fails `verify`. |
| 10 | Architecture | pass. The texts load through `load_texts`, and `state.py` stays pure. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 4, feature)
  error: A live check is owed and not recorded. Do the steps in intents/4-single-agent-baseline/review.md → ## Live check, then set live_checked: <date> in intents/4-single-agent-baseline/metadata.yml.
  note:  22 file(s), 2992 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check, which is the owner's to clear and
not a rework finding.

## Findings

### HIGH

- **HIGH (H1)** `src/mediathek/baseline.py:161,386`. **The
  argument-validation error texts are unproven.** This covers decision 2a
  and B4's "error: <reason>".
  - **The path is reached.** R25, which replaces the text with `"zzz"`, is
    killed by `test_invalid_arguments_are_an_error_result`.
  - **R19: decision 2a is unproven on the `run_tool` path (`:386`).**
    Putting the literal text back leaves the suite green. The sentinel test
    reaches only `_search`'s copy at `:161`.
  - **R20 and R02: the reason inside the parentheses is never checked.**
    With `problems=""` at either site, the suite stays green.
  - **R21: the frame name on this path is unproven.** Hard-coding
    `"search"` survives, because no test sends invalid arguments to
    `subtitles`.
  - **Needs rework (tests only):**
    - **(a)** A sentinel test: `with_sentinels(monkeypatch,
      "invalid_arguments")`, with a `search` call through the loop with
      `{"terms": "x", "size": 0}`. This kills R19.
    - **(b)** Assert the reason: `size` for `size: 0` (the `:386` path), and
      `terms` for `{"terms": ""}` (the `:161` path). This kills R20 and R02.
    - **(c)** Script `subtitles` with `{}` and assert the reply starts with
      `<tool_result tool="subtitles">error: invalid arguments (`. This kills
      R21.

### LOW

- **LOW (L1)** `src/mediathek/baseline.py:132,142,144,149,150,194,382`.
  **Fixed model-read text is still in code.**
  - **What remains:**
    - the search line's field labels (`id: `, `topic: `,
      `subtitles: yes/no`);
    - the ` | ` separator;
    - the `…` that marks a cut description;
    - the `[hh:mm:ss] ` cue layout;
    - the B5 frame `<tool_result tool="…">…</tool_result>`, and its
      `"unknown"` name.
  - **The conflict:** amended Non-functional says "every text the model
    reads lives in `prompts/`". Every text decision 2a names has moved.
  - **Needs decision:**
    - **(a)** Treat these as B3/B5 layout, not prose, and amend the
      Non-functional line to say so. The reviewer recommends this: the frame
      is the injection boundary, and AC2's tests pin the layout.
    - **(b)** Move the labels into `baseline_tools.md` too.

- **LOW (L2)** `src/mediathek/prompts/baseline_tools.md:1-3`. **The header
  comment is stale.**
  - It names only `{problems}` and `{reminder}`, filled in by the loop.
  - The tools also fill `{problems}`, `{detail}` and `{count}`.
  - **Needs rework:** list all four placeholders and which code fills each.

- **Still open from round 2, worth a look (the owner's, above the Progress
  marker):**
  - L3: the plan's "under roughly 350 lines" and the spec's "about 80
    lines".
  - L4: bare-domain links pass, as amended B2 allows.

**Survivors** (exact old → new):

| Mutant | File:line | Old | New |
| --- | --- | --- | --- |
| R02 | baseline.py:161 | `return TEXTS["invalid_arguments"].format(problems=_problems(error))` | `return TEXTS["invalid_arguments"].format(problems="")` |
| R19 | baseline.py:386 | `wrap_result(name, TEXTS["invalid_arguments"].format(problems=_problems(error)))` | `wrap_result(name, f"error: invalid arguments ({_problems(error)})")` |
| R20 | baseline.py:386 | same | `wrap_result(name, TEXTS["invalid_arguments"].format(problems=""))` |
| R21 | baseline.py:386 | same | `wrap_result("search", TEXTS["invalid_arguments"].format(problems=_problems(error)))` |
| P10 (prose) | baseline_tools.md:51 | `error: unknown hit id (use an id from a search result of this run)` | `error: unknown hit id` |
| L02 (equivalent, = N36) | baseline.py:103 | the `re.sub(r"<!--.*?-->", …)` line | removed |
| G-pend (equivalent) | baseline.py:391 | `self.state.pending_chars += sum(` | `self.state.pending_chars = sum(` |

- **P10** is prompt prose. Its wording is for the owner's diff read.
- **L02** is equivalent: the file's only comment comes before the first
  `## ` section.
- **G-pend** is equivalent: `pending_chars` is reset at every call, and
  `add` runs once with content between two calls.

**Round-2 survivors, re-applied on the current code.** All are KILLED:

| Mutant | Killed by |
| --- | --- |
| N25, N26 | `test_the_80_percent_rule_forces_the_answer_on_its_own` |
| N30 | `test_only_the_characters_since_the_last_call_count`, `test_just_under_80_percent_does_not_force_the_answer` |
| N33 | `test_the_prediction_counts_the_invalid_answer_replies` |
| N35 | `test_latency_is_measured_from_the_first_model_call_only` |
| N41 | `test_an_unknown_tool_name_is_never_echoed_into_the_frame` |
| N53 | `test_ask_cleans_the_url_of_an_other_quote` |

**Lines changed since 10213c0.** All are killed:
- **Each fixed text put back into code:** R01, R03, R04, R07–R11, R14, R16
  and R18, by the sentinel tests `test_the_fixed_search_texts_are_loaded`,
  `…_subtitles_texts_…`, `test_the_cut_text_is_loaded`,
  `test_the_no_cues_text_is_loaded` and
  `test_the_unknown_tool_text_is_loaded`.
- **Placeholder filling (R05, R12, R15):** by `test_long_tool_errors_are_cut`
  and the cut tests.
- **The error cut (R06/B23, R13/B27) and "(no cues)" (R17/B34):** killed.
- **Decision 1a, `state.py:184`:**
  - R22 (`if items and label:`): by
    `test_a_blank_label_keeps_the_group_with_an_empty_label` and
    `test_ask_prints_a_group_with_an_empty_label_as_a_bare_heading`;
  - R23 (`if True:`): by `test_empty_group_is_dropped`;
  - R24 (the label bypasses link removal): by
    `test_links_in_a_label_are_removed_and_counted`.
- **The loaded file (P01–P09, P11):** by the cut, error, sentinel and
  sections-present tests.
- **The load path (L01, L03, L04):** killed.
- **Regressions sampled** on moved and nearby code: G-B28, G-B29, G-cut,
  G-cutn, G-read, G-S20, G-B02, G-M1a, G-M1b, G-B76, G-step, G-B70, G-C17,
  G-B13 and G-label are all killed.

The reviewer's report lists every killing test. It was returned to the
coordinator in this run and is summarised here.

**Judged, not findings:**
- **The bare `## ` heading for an empty-label group** is exactly what B12's
  `## <label>` gives with amended B2's `""`. `--json` gives `"label": ""`.
  Printing anything else would be a spec change, open to the owner but not
  owed.
- **The corrected Progress note on the 80 % rule is right.** Its test forces
  the 17th call at exactly 8,000 tokens, where the prediction rule gives
  8,000 + 2 × 772 = 9,544 ≤ 10,000.

**Round 2 findings: resolution**

| Round 2 | Resolution |
| --- | --- |
| H1 (a)(b)(c) | Resolved: N25, N26, N30 and N33 are killed. |
| H2 | Resolved: N35 and N53 are killed. |
| M1 (1a) | Resolved. `state.py:184` is `if items:`, and URL removals in a label still count. |
| L1 (2a) | Resolved for every listed text. The `:386` copy is unproven (H1), and the leftover labels are this round's L1. |
| L2 | Resolved: N41 is killed. |
| L3, L4 | No action; they are the owner's and still open. |

**KonMari note:**
- `TEXTS["invalid_arguments"].format(problems=_problems(error))` appears
  twice (`:161`, `:386`).
- `TEXTS[...].format(detail=error)[:_ERROR_MAX]` appears twice (`:168`,
  `:189`).
- Each pair could be one helper. Some tests overlap (the latency tests and
  the unknown-tool tests), but merging them would change assertions, so it
  is outside KonMari's reach.

## Not checked

- **Real `ChatAnthropic` behaviour:**
  - `temperature=0`;
  - the forced `tool_choice="answer"`;
  - the real `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid answer.
- **The chars ÷ 3 estimate on real German text.** Only a live run shows
  whether the 200,000 limit holds.
- **Real Langfuse nesting.** The suite checks it with a recording handler.
- **Answer quality:** the unsupported rate, the language, and how often a
  bare `## ` shows.
- **The UTF-8 fix on a real Windows pipe.** It was tested with a cp1252
  stand-in.
- **The wording of the moved texts (P10),** and the prompt against
  injection: the owner's diff read and step 3.5.
- **Not probed:** lone surrogates, Unicode format characters and
  full-width `ｈｔｔｐ`.
- **Not re-run this round:** B75n/m and the N0x link-removal set. Their
  lines are unchanged since 10213c0.

## Live check

- **Why it is owed:**
  - Rule 1: `baseline.py` and `cli.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, the token estimate against the
    real budget, Langfuse nesting, and real redirected output on Windows.
- **Setup,** on the final reviewed commit, after the rework:
  - In `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`,
    put `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and
    `LANGFUSE_SECRET_KEY` in `.env`.
  - Run `uv run mediathek config`. You should see `anthropic_api_key: set`
    and `tracing: on`.
- **Steps:**
  1. **Three questions (AC12).** Run `uv run mediathek ask "<a simple lookup>"`,
     then a breadth question, then one with little coverage. These are your
     own questions, not eval questions.
     - Each prints the question, then `## <label>` groups. A bare `## `
       means the model gave an empty label.
     - Items read `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary`, with a
       real broadcaster link indented under each.
     - At least one answer has a `[hh:mm:ss] "…"` quote under an item.
     - A quote without an item prints under `Other quotes:` with its title
       and link.
     - `Open questions:` appears only when there are some.
     - Each ends with `complete` or `partial: <reason>`, the stats line,
       optionally `n unsupported claims dropped`, and
       `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`
     - No traceback.
     - `<in>+<out>` is under 200,000.
     - No summary, label or open question contains a link.
  2. **Langfuse.**
     - You should see 3 traces named `mediathek-baseline`, each with the
       question as input and the model and `search`/`subtitles` calls nested
       under it.
  3. **`--json` redirected to a file.**
     - Run
       `uv run mediathek ask "<a question whose sources have umlauts>" --json > out.json`.
     - Then run
       `uv run python -c "import json; d=json.load(open('out.json', encoding='utf-8')); print(sorted(d), d['answer']['complete'])"`.
     - You should see no `UnicodeEncodeError`, then `['answer', 'stats']`
       followed by `True` or `False`.
     - Delete `out.json` afterwards.
  4. **The blank key.**
     - In Git Bash, run `ANTHROPIC_API_KEY= uv run mediathek ask "x"; echo "exit $?"`.
     - In PowerShell, comment out the key in `.env` instead.
     - You should see `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`,
       then `exit 1`, and no new Langfuse trace.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at e35dd60):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "75 files already formatted", mypy "no issues found in 24 source files",
  pytest 479 passed. This matches the reviewer and the implementer.
- `npm run check:intent`: FAIL only on the owed live check, with 22 files
  and 2992 lines. This matches.
- **Every surviving mutant this review lists** was re-applied by byte
  replacement, run against the full `uv run pytest -q -x`, and restored by
  copy. R02, R19, R20, R21, P10, L02 and G-pend all SURVIVED, matching.
- **Every round-2 mutant the rework claims to kill** was re-applied: N25,
  N26, N30, N33, N35, N41 (on the reworked `TEXTS["no_such_tool"]` line) and
  N53. All are KILLED, by the tests named above.
  - Under `-x`, N30's first failure is
    `test_just_under_80_percent_does_not_force_the_answer`, which the
    implementer and the reviewer both list for it.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify`, `check:intent`, `sdlc:scan` (`sampled: no`) and
  `size:baseline` (`{}`);
- `git merge-tree --write-tree main HEAD` exited 0;
- 63 mutants, run against the full suite without `-x`, each restored by copy
  and checked with `git diff --quiet`;
- a probe with no network: an invalid `search` gives
  `error: invalid arguments (terms: String should have at least 1 character)`;
- the arithmetic recomputed: 772, 9,544 and 1,544;
- the `plan.md` edit sits below the Progress marker only.

**Taken on trust:**
- that `tool_choice="answer"` and `temperature=0` work on the live API;
- that Langfuse renders one trace per root chain;
- the round-1 and round-2 mutants not re-run (named under Not checked).

# Round 2 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: 10213c0f5be5ead3c4d95b2fcf4c0d1103b4c407
- round: 2
- sampled: no
- run: auto
- live-check: owed

**Why this tier.** The path input sets it, and the other two inputs agree:
- **Paths:** these are all Reviewed by path:
  - `src/mediathek/prompts/baseline.md`;
  - the new `src/mediathek/prompts/baseline_tools.md`;
  - `src/mediathek/config.py`;
  - `.env.example`.
- **Metadata:** `review_tier: reviewed`.
- **This round:** it has HIGH findings.

**Why this verdict.**
- **Needs rework (mechanical):**
  - H1 and H2: test gaps, among them the spec's 80 % rule. Its test was
    deleted in the rework.
  - L2: the `unknown` frame name is untested.
- **Needs decision (the owner), so the auto run stops:**
  - M1: a blank label now drops verified items without counting them;
  - L1: the B3/B4 tool texts stay in code.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 4` printed
`nth attested auto change = 1, every 3, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.

**Main has moved.** `main` is at 5743c7e (the owner's "Rename outline.md to
OUTLINE.md"), one commit past the base 38efce1.
- `git merge-tree --write-tree main HEAD` merges cleanly.
- A rebase before the merge would start a new review round.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rework is the eight owner decisions plus the round-1 mechanical findings. The extra behaviour (a blank label drops its group) is under pass 3. |
| 2 | Type check | pass. It fails only on the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | findings (2): M1, L1 |
| 4 | Tests prove the behaviour | findings (2): H1, H2, plus L2. 79 mutants: 69 killed, 10 survived, 3 of them equivalent. |
| 5 | Conventions | findings (1): L1 |
| 6 | Numbers in prose | findings (1): L3 |
| 7 | Documentation | pass. `CLAUDE.md` changes exactly the lines decision 8 allows. `README.md` and `.env.example` are accurate. |
| 8 | Guardrails and hygiene | pass. Only sentinel keys, no new dependency, and the wheel ships both prompt files. |
| 9 | Repository-specific footguns | pass. The round-1 cp1252 footgun is fixed for every command (`cli.py:236-240`). |
| 10 | Architecture | pass. `_without_links` is pure and in the core; `load_texts` sits beside `load_prompt`. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 4, feature)
  error: A live check is owed and not recorded. Do the steps in intents/4-single-agent-baseline/review.md → ## Live check, then set live_checked: <date> in intents/4-single-agent-baseline/metadata.yml.
  note:  22 file(s), 2754 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check. Per the review skill, that is the
owner's to clear and not a rework finding.

## Findings

### HIGH

- **HIGH (H1)** `src/mediathek/baseline.py:347-350,374,430`. **Three parts
  of the amended B8 budget rule are unproven.**
  - **The 80 % rule (N25, N26).** The rework deleted
    `test_token_budget_forces_the_answer_at_80_percent`. AC6 and the plan
    both require that case.
  - **The 80 % rule is not dead code**, contrary to Progress. The
    prediction uses only the last call, while `tokens` is cumulative.
  - **A run where it fires on its own.** The reviewer ran this against the
    real modules with a fake model:
    - settings: budget 10,000, output limit 256, 30 steps;
    - the fake: 16 replies of 450+50 tokens, then an answer;
    - result: forced only at call 17, at exactly 80 %. There,
      8,000 + 2 × 776.3 ≤ 10,000, so the prediction rule doesn't fire.
  - **The pending characters (N30).** Nothing shows that only the
    characters added since the last call count.
  - **The invalid-answer replies (N33).** Nothing shows that they are
    counted.
  - **Needs rework:**
    - **(a)** The 80 % scenario as a test, at exactly 80 % plus a 79.99 %
      companion. This kills N25 and N26.
    - **(b)** Two tool calls, one with a large result and one with a small
      one. Assert that the third call's decision uses only the second
      result. This kills N30.
    - **(c)** An invalid `answer` beside a `search`, where the
      `invalid_answer` and `not_run` characters tip the next call into being
      forced. This kills N33.
  - **Worth a look (the owner):** at the defaults the 80 % rule is
    near-redundant. Dropping it would be a spec change. While the spec keeps
    it, it must be tested.

- **HIGH (H2) Spec behaviours whose tests pass without proving them.** Needs
  rework: one test per mutant.
  - **N35** (`baseline.py:362`, B10: latency runs from the first model
    call).
    - With the mutant, the clock restarts at every call.
    - Test: two or three calls, with a patched `_now` returning distinct
      times; assert `latency_s == last - first`.
  - **N53** (`cli.py:184`, B12: every printed line is cleaned).
    - The `Other quotes` url is printed without `_clean`.
    - Test: plant ESC in `url_website` of a hit whose quote prints under
      `Other quotes:`, and assert it is stripped.

### MEDIUM

- **MEDIUM (M1)** `src/mediathek/state.py:183-185`. **A blank label
  silently drops verified items.**
  - **What the code does:** a group whose label is blank, whether after
    link removal or as drafted (`"   "`), is dropped with its items, and
    the items are not counted in `unsupported`. Before the rework, such a
    group was kept with an empty label.
  - **What the spec says:** amended B2 says "a blank label or open question
    is dropped as above". Nothing above defines dropping a label.
  - **Why it matters:** checked programmes vanish without a trace. That
    skews the later accuracy comparison.
  - **Needs decision:**
    - **(a)** keep the group with an empty label;
    - **(b)** drop the group and count each item in `unsupported`;
    - **(c)** keep today's behaviour, and say so in B2.

### LOW

- **LOW (L1)** `src/mediathek/baseline.py:163,171,180,182,187,204-205,382`.
  **Model-read texts remain in code.**
  - **The texts:**
    - `error: unknown hit id (use an id from a search result of this run)`,
      which contains an instruction;
    - `error: since must be a date like 2025-07-31`;
    - `error: this programme has no subtitles`;
    - `no hits`;
    - `(no cues)`;
    - `… (cut: n more cues)`;
    - `error: no such tool`.
  - **The conflict:** amended Non-functional says "every text the model
    reads lives in `prompts/`", then lists texts that do not include these.
  - **Needs decision:**
    - **(a)** move them to `baseline_tools.md` too;
    - **(b)** amend the line to "the tool result texts of B3 and B4 stay in
      code".

- **LOW (L2)** `src/mediathek/baseline.py:382`. **The `unknown` frame name
  is untested.**
  - **The surviving mutant:** N41.
  - **Needs rework:** call a tool named `x">` and assert the result starts
    with `<tool_result tool="unknown">`.

- **LOW (L3) Stale estimates in the spec and plan.**
  - The plan expects `baseline.py` "under roughly 350 lines"; it is 461.
  - The spec's "Assumptions" says the loop is "about 80 lines".
  - The size budget passes. **Worth a look (the owner):** both sit above the
    Progress marker.

- **LOW (L4)** `src/mediathek/state.py:107`. **Bare-domain links pass.**
  `evil.example/x` passes, as the amended B2 definition allows. Worth a look.

**Equivalent mutants (no test expected):**
- N36 (comment stripping in `load_texts` removed) and N60 (the same without
  `re.DOTALL`): the file's only comment precedes the first `## ` and is
  discarded with it.
- N45 (the dead `answer` arm restored): an `answer` call never reaches
  `run_tool`.

**Survivors to re-run after rework** (exact old → new):

| Mutant | File | Old | New |
| --- | --- | --- | --- |
| N25 | baseline.py:348 | `self.state.tokens * 100 >= budget * FORCE_AT_PERCENT\n            or ` | `` |
| N26 | baseline.py:348 | `self.state.tokens * 100 >= budget * FORCE_AT_PERCENT` | `… > budget * FORCE_AT_PERCENT` |
| N30 | baseline.py:374 | `        self.state.pending_chars = 0\n` | `` |
| N33 | baseline.py:430 | `self.add(messages, replies)` | `messages.extend(replies)` |
| N35 | baseline.py:362 | `        if self.started is None:\n            self.started = _now()` | `        if True:\n            self.started = _now()` |
| N41 | baseline.py:382 | `return wrap_result("unknown", "error: no such tool")` | `return wrap_result(name, "error: no such tool")` |
| N53 | cli.py:184 | `lines.append(f"  {_clean(quote.url)}")` | `lines.append(f"  {quote.url}")` |

### Round 1 findings: resolution

| Round 1 | Resolution |
| --- | --- |
| H1 | Resolved: S20 is killed. |
| H2 (1a) | Resolved. `_without_links` covers the summary, the label and the open questions, and counts each removal. The label part left M1 open. |
| H3 | Resolved: all killed. |
| M1 (2a) | Resolved in code. The force rule is `tokens + 2 × predicted > budget` (`:349`), and no call is made when `tokens + predicted > budget` (`:397`). The boundaries recompute: 152/153 and 364/365. The test gaps are H1. |
| M2 (3a) | Resolved. `main` reconfigures stdout and stderr before parsing (N55, N57–N59 killed). |
| M3 (4b) | Resolved. `Quote.title` and `Quote.url` come from the hit, and `Other quotes:` names the source. The url's cleaning is H2/N53. |
| M4 (5a) | Resolved for the listed texts, and the wheel ships `baseline_tools.md`. The B3/B4 texts are L1. |
| M5, L1 | Resolved: all killed. |
| L2 (6) | Resolved: B76 is killed. |
| L3 (7) | Resolved: N56 is killed. |
| L4 (8) | Resolved: `CLAUDE.md` lines 15 and 25. |
| L5 | Resolved in the docstring. The spec's own number is L3. |
| L6 | The dead `answer` arm is removed. |

B75's target line is gone. The no-call check at `:397` replaces it, and both
of its boundary mutants are killed:
- B75n by `test_no_call_is_made_that_would_cross_the_budget[364-2]`;
- B75m by `[365-1]`.

**New mutants killed** (one per changed behavioural line since feb2cdb):
- N01–N09, N13 and N14, the link removal: by the
  `test_links_in_*` tests and `test_item_fields_come_from_the_hit`.
- N10q–N12, the quote source and the `seen` requirement: by
  `test_ask_quote_without_an_item_names_its_source` and
  `test_quote_of_a_hit_no_search_returned_is_dropped`.
- N20–N24, N27–N29, N31, N32 and N34, the prediction: by
  `test_the_answer_is_forced_when_two_more_calls_would_not_fit[152/153]`,
  `test_a_spent_budget_makes_no_further_call` and
  `test_the_prediction_counts_the_reminder_text`.
- N37–N40 and N42–N44, the loaded texts: by
  `test_the_tools_use_the_loaded_texts`,
  `test_the_loop_sends_the_loaded_texts_back`,
  `test_an_invalid_draft_counts_as_a_miss` and
  `test_answer_beside_other_calls_answers_them_all`.
- N50–N52 and N54, `Other quotes`: by
  `test_ask_quote_without_an_item_names_its_source`.
- N55–N59, UTF-8 and the heading: by
  `test_main_writes_utf8_to_redirected_output` and `…_errors`,
  `test_subtitles_prints_lines_and_summary`, and
  `test_ask_marks_a_partial_answer_and_always_prints_the_honesty_line`.

The reviewer's report lists every mutant with its exact change and killing
test. It was returned to the coordinator in this run and is summarised here.

**The implementer's assumptions, judged against the spec:**
- **The URL pattern matches anywhere.** Accepted: it serves the stated goal.
- **A blank-label group is dropped, uncounted.** Not settled: M1.
- **A quote also needs its hit in `seen`.** Accepted, since 4b needs the
  hit; N12 is killed.
- **"The 80 % rule is now dead code."** False: H1.
- **The latency clock starts at the first model call.** This matches B10,
  but it is not fully proven: N35.
- **The B4 texts stay in code.** A defensible reading of the list: L1.

## Not checked

- **Real `ChatAnthropic` behaviour:**
  - `temperature=0`;
  - the forced `tool_choice="answer"`;
  - the real `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid answer.
- **The chars ÷ 3 estimate on real German text** and the per-message
  overhead. Only a live run shows whether the 200,000 limit holds.
- **Real Langfuse nesting.** The suite checks `parent_run_id` with a
  recording handler.
- **Answer quality:** the unsupported rate, the language, and how often a
  real model writes links or blank labels.
- **The UTF-8 fix on a real Windows console and pipe.** It was tested with a
  cp1252 `TextIOWrapper` stand-in.
- **Lone surrogates** from JSON `\ud800` escapes. This was not probed.
- **Unicode format characters and full-width `ｈｔｔｐ`.** This predates the
  intent.
- **Prompt wording against injection** (step 3.5), and mutation of prompt
  prose.

## Live check

- **Why it is owed:**
  - Rule 1: `cli.py` and `baseline.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, the token estimate against the
    real budget, Langfuse nesting, and real redirected output on Windows.
- **Setup,** after the rework, on the reviewed commit:
  - In `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`,
    put `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and
    `LANGFUSE_SECRET_KEY` in `.env`.
  - Run `uv run mediathek config`. You should see `anthropic_api_key: set`
    and `tracing: on`.
- **Steps:**
  1. **Three questions (AC12).** Run `uv run mediathek ask "<a simple lookup>"`,
     then a breadth question, then one with little coverage. These are your
     own questions, not eval questions.
     - Each prints the question, `## <label>` groups, and items as
       `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary`, with a real
       broadcaster link indented under each.
     - At least one answer has a `[hh:mm:ss] "…"` quote under an item.
     - A quote without an item prints under `Other quotes:` with its title
       and link.
     - `Open questions:` appears only when there are some.
     - Each ends with `complete` or `partial: <reason>`, the stats line,
       optionally `n unsupported claims dropped`, and
       `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`
     - No traceback.
     - `<in>+<out>` is under 200,000.
     - No summary, label or open question contains a link.
  2. **Langfuse.**
     - You should see 3 traces named `mediathek-baseline`, each with the
       question as input and the model and `search`/`subtitles` calls nested
       under it.
  3. **`--json` redirected to a file.**
     - Run
       `uv run mediathek ask "<a question whose sources have umlauts or ♪>" --json > out.json`.
     - Then run
       `uv run python -c "import json; d=json.load(open('out.json', encoding='utf-8')); print(sorted(d), d['answer']['complete'])"`.
     - You should see no `UnicodeEncodeError`, then `['answer', 'stats']`
       followed by `True` or `False`.
     - Delete `out.json` afterwards.
  4. **The blank key.**
     - In Git Bash, run `ANTHROPIC_API_KEY= uv run mediathek ask "x"; echo "exit $?"`.
     - In PowerShell, comment out the key in `.env` instead, since an empty
       variable is removed there and `.env` would win.
     - You should see `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`,
       then `exit 1`, and no new Langfuse trace.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 10213c0):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "75 files already formatted", mypy "no issues found in 24 source files",
  pytest 463 passed. This matches the reviewer and the implementer.
- `npm run check:intent`: FAIL only on the owed live check, with 22 files
  and 2754 lines. This matches.
- **Every surviving mutant this review lists** was re-applied by byte
  replacement, run against the full `uv run pytest -q -x`, and restored by
  copy.
  - N25, N26, N30, N33, N35, N41 and N53 SURVIVED, matching.
  - The equivalents N36 and N45 SURVIVED, matching. N60 was not re-run.
- **Every round-1 mutant the rework claims to kill** was re-applied:
  - S12b, S36, S37, B02, B13, B16, B18, B23, B27, B28, B29, B30, B34, B66,
    B81, C06, C07, C08, C09 and C17 were applied with their round-1 text;
  - S20, S19, B76, B70 and B78 were applied as S20r, S19r, B76r, B70r and
    B78r, with the same change on the reworked lines.
  - Every one is KILLED, by the test the implementer and the reviewer name.
    For example: S20r by `test_quote_is_not_matched_against_another_hits_cues`,
    B76r by `test_token_budget_wins_when_the_step_limit_also_holds`, and
    B70r and B78r by `test_latency_runs_from_the_first_model_call_to_the_end`.
  - B75n and B75m were not re-run; they are taken from the review.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify` and `check:intent`, as above;
- `sdlc:scan` printed `sampled: no`;
- 79 mutants, each restored by copy and checked with `git diff --quiet`;
- the 80 % reachability run against the real modules with a fake model;
- the boundary arithmetic, recomputed by hand;
- `uv build --wheel --offline`: the wheel has both prompt files;
- a key grep of the diff: only sentinels;
- `git merge-tree --write-tree main HEAD`: a clean merge.

**Taken on trust:**
- that `tool_choice="answer"` and `temperature=0` work on the live API;
- that Langfuse renders one trace per root chain.

# Round 1 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: feb2cdbde6ffbc9e3ebe05e2d8afa30233bc71a3
- round: 1
- sampled: no
- run: auto
- live-check: owed

**Why this tier.** The path input sets it. `src/mediathek/prompts/baseline.md`,
`src/mediathek/config.py` and `.env.example` are all Reviewed by path. The
other two inputs agree: `metadata.yml` has `review_tier: reviewed`, and this
round has HIGH findings.

**Why this verdict.**
- There are HIGH findings that need rework: test gaps on spec behaviours,
  including the B2 citation rule.
- Five findings need the owner's decision, so the auto run stops.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 4`
printed `nth attested auto change = 1, every 3, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The diff is subtasks 1–9. The extra `model_name` keyword and the "Other quotes" section are recorded in Progress. |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | findings (5) |
| 4 | Tests prove the behaviour | findings (4). 172 mutants: 139 killed, 33 survived, 7 of them equivalent. |
| 5 | Conventions | findings (1): instructions outside `prompts/` |
| 6 | Numbers in prose | findings (1) |
| 7 | Documentation | findings (1): `CLAUDE.md` |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass. A new footgun is proposed below. |
| 10 | Architecture | pass. One nit, at the end. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 4, feature)
  note:  21 file(s), 2101 line(s) changed outside intents/.
exit: 0
```

## Findings

### HIGH

- **HIGH (H1)** `src/mediathek/state.py:161`, `tests/test_state.py:142`.
  **B2's rule that this hit's subtitles must have been read is not
  proven.**
  - **The surviving mutant:** S20, `read.get(draft_quote.hit_id, ())` →
    `read.get(draft_quote.hit_id, next(iter(read.values()), ()))`. With it,
    a quote naming an unread hit is matched against another hit's cues.
  - **Why the test misses it:** `test_quote_needs_subtitles_read_in_this_run`
    uses only `read={}`.
  - **Needs rework:** a case where the quote names `h1`, `read` holds only
    `h2`, and `h2`'s cues contain the quote text at that `start_s`. Assert
    the quote is dropped and `unsupported == 1`.

- **HIGH (H2)** `src/mediathek/state.py:154,158,168`, printed at
  `cli.py:156,174,184`. **Model free text can carry a link or a quote no
  tool returned.**
  - **Unchecked fields:** `summary`, `label` and `open_questions` are only
    stripped and capped. A summary like `"… siehe https://evil.example"`, or
    an invented quote inside an open question, reaches the plain output and
    `--json`.
  - **Why it matters:** a planted description could also steer the model
    into writing one. This contradicts the spec's Interpretation that "a
    baseline answer cannot contain a link the tools did not return".
  - **Every other path is closed:**
    - item URLs come only from `hit.url_website`;
    - quotes must match cues that were shown;
    - partial and forced answers go through `build_answer`;
    - `--json` dumps only `Answer`;
    - "Other quotes" holds only checked quotes.
  - **Needs decision:** choose one:
    - **(a)** strip or reject URLs in model free text, counting each in
      `unsupported`;
    - **(b)** drop the drafted item or question that contains one;
    - **(c)** narrow the spec's claim to "no item link".

- **HIGH (H3) Spec behaviours whose tests pass without proving them.** Each
  mutant below survives the full suite. Needs rework: one test per mutant.
  - **B18** (`baseline.py:145`, B3: `since` reaches the query).
    - Change: `since=since, size=args.size)` → `since=None, size=args.size)`.
    - Test: assert that a hit before `since` is filtered out of the tool
      text and out of `state.seen`.
  - **B81** (`baseline.py:260`, B7/B9: the key reaches the client).
    - Change: the `api_key=settings.anthropic_api_key,` line removed.
    - Why it matters: pydantic-settings doesn't export a `.env`-only key to
      `os.environ`, so without this line the key never reaches the client.
    - Test: assert
      `model.anthropic_api_key.get_secret_value() == "sk-sentinel-0123456789"`.
  - **B70 and B78** (`baseline.py:306`, `:294`, B10: `latency_s`).
    - Changes: `latency_s=0.0`, and `self.started = time.monotonic() - 5`.
    - Test: a scripted clock, asserting the exact difference.
  - **C17** (`cli.py:176`, B12: each quote prints under its own item).
    - Change: `quotes = list(answer.quotes)`.
    - Test: two items with one quote each.
  - **B66** (`baseline.py:364`, B6: `answer` after another tool call).
    - Change: `answer_call = calls[0] if calls and calls[0]["name"] == "answer" else None`.
    - Test: a reply `(SEARCH, ANSWER)` ends the run with that answer.
  - **C06** (`cli.py:158`, B12: printed lines are cleaned).
    - Change: `f"  {_clean(item.url)}"` → `f"  {item.url}"`.
    - Test: plant ESC in `url_website` and assert it is stripped.

### MEDIUM

- **MEDIUM (M1)** `src/mediathek/baseline.py:316-324,358`. **The token
  budget can be overshot, so AC12 ("under 200,000") isn't guaranteed.**
  - **Why:** the check uses cumulative tokens, and every call re-sends the
    whole conversation. Two paths go over:
    - the forced call at ≥ 80 % adds the full context's input tokens plus
      up to 4,096 output tokens;
    - an unforced call just under 80 % can itself pass 100 %.
  - The loop still stops.
  - **Needs decision:** choose one:
    - **(a)** predict the next call's cost (the last call's input plus
      `baseline_max_output_tokens`), and force the answer or stop before
      crossing the budget;
    - **(b)** accept an overshoot of one call, and reword AC12 and the
      README.

- **MEDIUM (M2)** `src/mediathek/cli.py:226,228`. **Redirected output can
  crash with `UnicodeEncodeError` after a paid run.**
  - **Why:** on Windows a piped or redirected stdout is cp1252. Characters
    like ♪ (common in subtitles), → or ≈ (common in model prose) raise
    `UnicodeEncodeError` on `--json > out.json` or `| jq`, after every model
    call has been paid for.
  - **What it contradicts:** B12's "never a traceback" and AC12. `search`
    and `subtitles` have the same exposure already.
  - **Needs decision:** choose one:
    - **(a)** `sys.stdout.reconfigure(encoding="utf-8")` in `main`;
    - **(b)** `errors="replace"`;
    - **(c)** document `PYTHONUTF8=1`.

- **MEDIUM (M3)** `src/mediathek/cli.py:178-181`. **"Other quotes" lines
  carry no source.**
  - **What happens:** a checked quote whose hit has no item prints as
    `- [hh:mm:ss] "text"`, with no title, id or link. `--json` keeps the
    `hit_id`.
  - **Needs decision:** choose one:
    - **(a)** drop such quotes and count them;
    - **(b)** add the hit's title and URL to `Quote`;
    - **(c)** print the hit id.

- **MEDIUM (M4)** `src/mediathek/baseline.py:43,98-105,216-243,370-373`.
  **Model-facing instructions live outside `prompts/`.**
  - **What:** the tool descriptions, the `Field(description=…)` texts,
    `REMINDER`, and the "call answer alone" and "invalid answer" texts.
  - **What it contradicts:** `CLAUDE.md` says "Prompts live only in
    `src/mediathek/prompts/`", and principle 4 asks for one home per
    prompt. The texts also escape the `prompts/**` path rule.
  - **Needs decision:** choose one:
    - **(a)** move them into `prompts/` and load them;
    - **(b)** record in `docs/architecture.md` that tool schemas and
      descriptions are code, as an exception.

- **MEDIUM (M5)** `src/mediathek/baseline.py:126` (B3, B5). **"One line per
  hit" is untested against untrusted newlines.**
  - **The surviving mutant:** B13,
    `description = _line(hit.description or "")` →
    `description = hit.description or ""`.
  - **The risk:** a planted `\n id: … | …` could forge a hit line, and no
    test would notice.
  - **Needs rework:** plant `\n` and `\t` in a description, a title and a
    topic, and assert exactly one line per hit.

### LOW

- **LOW (L1) Guard and boundary survivors.** Needs rework: one test each.

  | Mutant | Target | Change |
  | --- | --- | --- |
  | S12b | state.py:111 | `> QUOTE_START_TOLERANCE_S:` → `>=`. There is no case at exactly 1.0 s. |
  | S19 | state.py:166 | `text=draft_quote.text.strip())` → `text=draft_quote.text)` |
  | S36 | state.py:82 | the `items` list cap removed |
  | S37 | state.py:95 | the `quotes` list cap removed |
  | B02 | baseline.py:110 | `r"</\s*(tool_result)"` → `r"</(tool_result)"`. The whitespace form is not planted. |
  | B16 | baseline.py:144 | `args.since.strip()` → `args.since` |
  | B23 | baseline.py:154 | `[:_ERROR_MAX]` dropped from the search error |
  | B27 | baseline.py:175 | `[:_ERROR_MAX]` dropped from the subtitles error |
  | B28 | baseline.py:181 | `+ 1 >` → `+ 1 >=` (nothing is tested exactly at the cap) |
  | B29 | baseline.py:181 | `used + len(line) + 1 >` → `used + len(line) >` |
  | B30 | baseline.py:184 | `used += len(line) + 1` → `used += len(line)` |
  | B34 | baseline.py:191 | the `"(no cues)"` fallback removed |
  | B75 | baseline.py:358 | `tokens >= run_token_budget` → `>` |
  | C07 | cli.py:171 | the question printed without `_clean` |
  | C08 | cli.py:185 | `stop_reason` printed without `_clean` |
  | C09 | cli.py:164 | the model name printed without `_clean` |

- **LOW (L2)** `src/mediathek/baseline.py:320-323`. **The stop-reason
  precedence is untested.**
  - **The surviving mutant:** B76, the token and step checks swapped.
  - **Today's behaviour:** "token budget" wins when both hold; the spec is
    silent.
  - **Needs decision:** confirm that "token budget" wins, then pin it with
    a test.

- **LOW (L3)** `src/mediathek/cli.py:182`. **The `Open questions:`
  heading.** B12 lists it unconditionally, but the code prints it only when
  there are questions. This deviation is recorded in Progress. **Needs
  decision:** accept the deviation, or always print the heading.

- **LOW (L4)** `CLAUDE.md:25` and `:14-15`. **Stale text.**
  - Line 25 says "ask is a stub for now".
  - Lines 14-15 list the installed dependencies without httpx (§2) or
    langchain-anthropic (§4).
  - The plan allowed only the "Today only" sentence to change. **Needs
    decision:** allow the two-line fix in this intent.

- **LOW (L5)** `src/mediathek/baseline.py:8`. **A wrong number.** The
  docstring says the loop is "about 80 lines"; it is about 150. Needs
  rework: drop or correct the number.

- **LOW (L6) Dead code.** Worth a look.
  - `name == "answer"` in `run_tool` (`:347`) can't run (B36 and B36b are
    equivalent).
  - The `OverflowError` arm in `_search` (`:148`) is unreachable but
    harmless (B15 is equivalent).

**Equivalent mutants (no test expected):**
- S12 (`>` → `>= +0.01`);
- S35 (`extra="allow"`);
- B15 (the `OverflowError` arm);
- B36 and B36b (the dead `answer` branch);
- B68 (`loop.run({})`: LangChain's context-variable config propagation
  still nests);
- B79 (the `RunnableLambda` name: `run_name` overrides it).

**Killed mutants.** 139 were killed. They span:
- `state.py`: S01–S34, except the survivors above;
- `baseline.py`: B01–B80, except the survivors above;
- `cli.py`: C01–C37, except the survivors above;
- `config.py`: K01–K09;
- the moved formatters: F01–F06.

The killing tests include:
- `test_happy_path`;
- `test_step_limit_forces_the_answer_on_the_last_call`;
- `test_token_budget_forces_the_answer_at_80_percent`;
- `test_one_root_run_holds_every_model_and_tool_event`;
- `test_two_plain_replies_end_the_run`;
- `test_an_invalid_draft_counts_as_a_miss`;
- `test_search_lines_have_the_fields_and_no_url`;
- `test_search_defuses_a_planted_closing_tag`;
- `test_subtitles_are_cut_at_the_character_cap`;
- `test_make_model_builds_the_configured_chat_model`;
- `test_ask_prints_the_layout`;
- `test_ask_json_is_one_object_with_answer_and_stats`.

The reviewer's report lists each killed mutant with its line, change and
killing test. It was returned to the coordinator in this run and is
summarised here.

**Do the tests prove the behaviour?** Mostly. The loop, the limits, the
forced `tool_choice`, the trace nesting, the settings and the layout are
well pinned. The gaps are H1 and H3, where tests pass rather than prove.
The most important is S20, on the citation check.

**The implementer's assumptions, checked against the spec:**
- `read` holds only the cues that were shown: it agrees with B2, and is
  proven (B31 killed).
- `model_name` is extra to B10's signature, and harmless.
- Token budget winning over the step limit is untested (L2).
- An invalid draft counting as a miss matches the plan, and is proven.
- A forced unusable draft ending the run at once matches B8, and is proven.
- "Other quotes" is outside B12 (M3).
- The invalid-settings wording fits B12.
- The em dash is fine in cp1252, but other characters crash when the output
  is redirected (M2).
- The `CLAUDE.md` line is stale (L4).

**A proposed pass-9 footgun:** Windows stdout is cp1252 when redirected, so
any `print` of third-party or model text can raise `UnicodeEncodeError`.

**Nit:** `baseline._problems` repeats `cli._describe`. That format could
live in the core.

## Not checked

- **Real `ChatAnthropic` behaviour.** Only a live run shows these:
  - whether `temperature=0` is accepted;
  - whether `tool_choice="answer"` forces the tool on the API;
  - the real `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid-answer reply.
- **Real Langfuse nesting,** one trace per question in the UI. The suite
  checks `parent_run_id` with a recording handler.
- **Answer quality on real questions:** the unsupported rate and the
  language. That is for the live check and the judge.
- **The token overshoot on real context sizes.** It follows from reading the
  code; it was not measured.
- **Unicode format characters** (bidi and zero-width) are not stripped by
  `_clean`. That rule predates this intent.
- **The `--json` encoding crash** was reproduced through a bare `print`,
  not through `mediathek ask`.
- **The prompt's wording against injection** is step 3.5.
- **Mutation coverage of prompt prose** is not possible.

## Live check

- **Why it is owed:**
  - Rule 1: `cli.py` and `baseline.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, Langfuse nesting, and the
    encoding of redirected output.
- **Setup,** after the rework, on the reviewed commit: in the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`, put
  `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` in
  `.env`.
  - Check with `uv run mediathek config`: you should see
    `anthropic_api_key: set` and `tracing: on`.
- **Steps:**
  1. Run `uv run mediathek ask "<a simple lookup>"`, then a breadth
     question, then one with little coverage. These are your own questions,
     not eval questions.
     - Each prints the question, `## <label>` groups, and items as
       `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary` with a real
       broadcaster link indented under them.
     - At least one answer has a `[hh:mm:ss] "…"` quote.
     - Each ends with `complete` or `partial: …`, then the stats line, then
       `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`
     - No traceback.
     - The token sum is under 200,000.
     - No summary or open question carries a link or a quote the items don't
       show.
  2. Open Langfuse.
     - You should see 3 traces named `mediathek-baseline`, each with the
       question as input and the model and `search`/`subtitles` calls nested
       under it.
  3. Run `uv run mediathek ask "<any>" --json > out.json`, then
     `uv run python -c "import json; json.load(open('out.json', encoding='utf-8'))"`.
     - You should see no `UnicodeEncodeError`, and one JSON object with
       `answer` and `stats`.
  4. Run `ANTHROPIC_API_KEY= uv run mediathek ask "x"` in Git Bash, then
     `echo $?`.
     - You should see
       `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`, exit
       code `1`, and no request.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at feb2cdb):
- `npm run verify` exited 0: kit tests 375/375, ruff check passed, 73 files
  already formatted, mypy found no issues in 24 source files, and pytest
  passed 415. This matches the reviewer and the implementer.
- `npm run check:intent`: PASS, with 21 files and 2101 lines changed. This
  matches.
- **Every surviving mutant the review lists** was re-applied by byte
  replacement, run against the full `uv run pytest -q -x`, and restored by
  copy. All 31 SURVIVED, matching the review:
  - not equivalent: S20, S12b, S19, S36, S37, B02, B13, B16, B18, B23, B27,
    B28, B29, B30, B34, B66, B70, B75, B76, B78, B81, C06, C07, C08, C09,
    C17;
  - equivalent: S35, B15, B36, B68, B79.
  - S12 and B36b were not re-run separately; their equivalence is taken
    from the review.
- **Harness sanity check:** B17 (`channel=None`) is KILLED by
  `test_search_passes_the_arguments_on`.
- **M2 reproduced:** `uv run python -c "print('\u266a x')" | cat` raises
  `UnicodeEncodeError: 'charmap' codec can't encode character '\u266a'`.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify` and `check:intent`, as above;
- `sdlc:scan` printed `sampled: no`;
- pytest with sockets blocked: 415 passed, with the blocker checked against
  `api.anthropic.com`;
- 294 tests on `main` from `git archive`;
- `uv build --wheel --offline`: the wheel contains
  `mediathek/prompts/baseline.md`;
- `uv.lock` adds `langchain-anthropic` 1.9.0, `anthropic` 2.18.0, `jiter`
  and `docstring-parser`;
- only sentinel keys in the diff;
- 172 mutants, each restored by copy, with `git status` clean at the end.

**Taken on trust:**
- that `tool_choice="answer"` works on the live API;
- that the Langfuse handler renders one trace per root chain.
