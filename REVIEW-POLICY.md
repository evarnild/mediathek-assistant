# Review policy

How a change to mediathek-assistant gets reviewed before it merges into `main`.
The `/review` skill and the `mediathek-assistant-reviewer` agent both run exactly
these passes. Changing this file is itself a **Reviewed**-tier change.

Merges are local (`git merge` on `main`, then push if a remote exists).
There is no PR. The review report lives in `intents/<id>-<slug>/review.md`
and is updated in place as the change evolves. You act on its verdict line.

## Tiers

Review effort matches what a mistake would cost. Three inputs decide the
tier, applied in order. **Nothing lowers a tier automatically**: only an
edit to this file can.

1. **Paths** (table below) set the default. The tier is the highest one any
   touched path asks for.
2. **The intent** can raise it, through `review_tier:` in `metadata.yml`.
3. **The report** can raise it. Any CRITICAL or HIGH finding escalates to
   Reviewed, and so does a "Not checked" item that bears on what a user
   receives or on data handling.

You may escalate by hand at any time without giving a reason.

| Tier | What happens | What you do | Paths / changes |
| --- | --- | --- | --- |
| **Automated** | `npm run verify` and `npm run check:intent` are green, then merge | nothing beyond merging | `intents/**` artefacts only; `docs/**`; `README.md` wording |
| **Attested** | `/review` runs every pass and writes `review.md` | read the report, not the diff; merge if you agree with its scope | `src/**` not listed below, tests-only changes, `scripts/**` not listed below, build config |
| **Reviewed** | the same report, and you read the diff | full read, then merge | this file; the kit's enforcement (`scripts/intent-check-lib.mjs`, `scripts/check-intent.mjs`, and the merge preconditions in `scripts/deliver-lib.mjs`, `scripts/deliver.mjs`); lint guardrails once they exist (a config change that loosens a rule, a raised or removed warning cap, a new disable comment in `src/`); `.claude/agents/**`, `.codex/agents/**`, `.claude/skills/**`; `.claude/settings.json` and the hook script it runs, `scripts/session-event.mjs` (they run in every session); **and these product paths:** prompts and agent instructions (`src/mediathek/prompts/**`, the judge's rubric in `evals/judge.py`), text sent to an external system without a human in between (`src/mediathek/api.py`, queries to MediathekViewWeb; `src/mediathek/tracing.py`, questions and answers to Langfuse), credential handling (`src/mediathek/config.py`, `.env.example`), and personal data (none is stored; a change that starts storing it is Reviewed and adds its paths here). **By meaning, as a backstop for anything those paths miss:** model prompts and agent instructions the product ships, anything that sends text to a user or an external system without a human in between, credential handling, and storage or logging of users' personal data |

**Approving means:** "I read what the checker did, I accept its scope,
including the Not-checked list, and I take responsibility for this change."
If in doubt, read the code; nothing stops you. That the AI missed something
is not a defence.

### Prerequisites: why Attested is available at all

- a context file the checker reads (`CLAUDE.md`);
- a meaningful test suite run by one command (`npm run verify`);
- this written policy.

If `npm run verify` stops running the tests, or a module loses its tests,
the Attested tier is suspended for those paths until the tests are back.
**Since §1, both the kit (`scripts/`, `npm run test:kit`) and the product
(`src/`, the pytest suite) meet this**; a `src/` module without tests falls
back to Reviewed.

### Against rubber-stamping

- **Sampling.** Every fifth attested manual change, and every third attested
  auto-run change, gets a full diff read after the merge. An auto-run change
  is one whose review header says `run: auto`; the two kinds are counted
  separately, and a review with no `run:` line counts as manual. Volume here
  is low, so a 1-in-20 rate would never fire, and an auto run has no owner
  prompt between its steps, hence 1 in 3.
  `npm run sdlc:scan -- --sample-due <auto|manual> --exclude <id>` says
  whether the change under review is the one. Mark it `sampled: yes` in its
  `review.md`. Anything you find that the checker missed is a defect in the
  checker: add a pass or a rule here, or move the path to Reviewed.
- **Quality per tier.** `npm run sdlc:scan` (and so `/grid`) counts
  follow-up fixes and reverts per tier and per run kind (`auto` | `manual`).
  A follow-up fix is a fix intent whose `follows_up:` names the intent whose
  change caused the defect; `/intent` sets it when the cause is known. A
  revert counts when its subject names the reverted `§`. If attested changes
  need follow-ups more often than reviewed ones, the boundary is wrong: move
  it.
- **Time-to-approve is not tracked.** Fast approval is not the goal.

## Live checks

Some behaviour only shows when the thing runs. A **live check** means you
run it yourself (the agent against a real or sandboxed conversation, a UI,
a hook in a real session) and record that you did, before the merge.

- **When one is owed.** `/review` sets `live-check: owed` when any of these
  holds:
  1. the diff touches a runtime path listed here. The product's runtime
     paths are `src/mediathek/cli.py` (entry point), `api.py`, `tracing.py`
     (integration adapters), `graph.py`, `nodes.py` and `baseline.py`;
  2. the diff touches `.claude/settings.json` (its hooks run in every
     session);
  3. a "Not checked" item is runtime behaviour that only a live run can
     show, such as model output on real input, a third-party API, a hook, or
     a real install. The report names which item.

  Otherwise it sets `live-check: not-needed`.
- **When an end-to-end suite stands in.** Once the project has an automated
  end-to-end suite (its command named here when it lands), it may replace a
  live check only when all of these hold: the check is owed by rule 1
  alone; a named scenario already covers the changed behaviour; the change
  is neither new behaviour nor visual; and `/review` ran the suite itself
  and it passed. Then `/review` sets `live-check: not-needed`, naming the
  scenario and the run. Anything else stays `owed`. You can always set it
  back to `owed`; at the Attested tier that is part of reading the report.
- **What the report says.** When a check is owed, `## Live check` lists
  concrete steps: the command, the input or fixture to start from, what to
  do, and what you should see. When none is needed, one line says why.
- **Who records it.** You, after doing the steps, or an agent on your
  request once you say you ran them (`intents/README.md` → "Who edits
  what"): `live_checked: <date>` in `metadata.yml`, like the other gates.
  If the check finds a defect, leave the date empty and send the change
  back to rework, or open a fix intent if the defect is out of scope.
- **An agent's own run is evidence, not the gate.** The reviewer or the
  implementer may run the thing and list what it saw under "Verified
  myself". That never fills `live_checked:`. The point is a check by
  someone other than the model that wrote and reviewed the code.
- **Enforced.** `npm run check:intent` fails while the current review says
  `owed` and `live_checked:` holds no date.

## Merging

An agent merges into `main`, pushes, deletes a branch or removes a worktree
**only when the owner explicitly asks for that action in the current
conversation**, never on its own initiative. A request covers the change it
names and does not carry over to the next one. "Go ahead" in reply to a
summary that proposed the merge counts. A standing instruction from an
earlier session, a memory or a `CLAUDE.local.md` brief does not.

Before the merge check runs, `review.md` and any `live_checked:` date must
be **committed to the branch**. The check reads the branch from git, so an
uncommitted report or date is invisible to it.

When asked to merge, the agent first checks the following, and refuses
naming the check that failed:

1. **The review covers what is being merged.**
   - The branch's **committed** `review.md` (`git show
     <branch>:intents/<id>-<slug>/review.md`) says `attest` or `escalate`.
   - Its `reviewed-commit` is an ancestor of the branch (`git merge-base
     --is-ancestor`). A rebase since the review means a new round.
   - Every commit after `reviewed-commit` touches only that intent's
     `review.md`, `metadata.yml` or `konmari.md` (`git log
     <reviewed-commit>..<branch>` with each commit's files): recording the
     review and the live check happens on top of the reviewed commit,
     anything else is unreviewed. The one exception is the KonMari step: a
     commit whose hash `konmari.md` lists under `## Tidied` or `## Reverted`
     (the `§<id> konmari:` tidy-up commits and, for a `discarded` outcome,
     their `git revert` commits) is also accepted, provided it touches
     nothing inside the intent's folder but `konmari.md`. A merge commit, or
     any other commit, still blocks.
2. `npm run check:intent <branch>` reports PASS, or ROUTE with the reason
   already stated in `review.md`.
3. No live check is owed without `live_checked:` recorded. `check:intent`
   covers this.

Then it merges with `--no-ff`, runs `npm run verify` on `main`, and does the
bookkeeping: `merged:` and `status: done` in `metadata.yml`. There is no
queue row to move: `npm run queue` is generated.

## Passes

Each pass reports `pass`, `findings`, or `not run` with the reason.

1. **Intent and plan match.** The diff does what `intent.md`'s outcome and
   `plan.md`'s subtasks say, and nothing more. Unplanned scope is a finding,
   and so is refactoring mixed into a feature, except the commits listed in
   the intent's `konmari.md` (pass 10).
2. **Type check.** Run `npm run check:intent` and paste its output. A
   `ROUTE` needs a stated reason or a re-declared type.
3. **Behaviour against the spec.** Every acceptance criterion in `spec.md`
   (features), or the reproduction in `intent.md` (fixes), is met. Check it
   in the code and tests, not in the implementer's summary.
4. **Tests prove the behaviour, not only pass.** Enumerate mutations from
   the diff, one per changed behavioural line. Revert each one, run the full
   suite, and confirm that something fails. Guard the harness by asserting
   that the file actually changed. Report killed and survived mutants per
   line. A fix must carry a test that failed before the fix.
5. **Conventions** (`CLAUDE.md`). The architecture boundaries and
   conventions written there hold. The layer and import boundaries in
   `docs/architecture.md` are pass 10's.
6. **Numbers in prose.** Every measurement in the intent's `plan.md`, `README.md`, intent
   artefacts and test comments can be reproduced.
7. **Documentation.** `README.md` documents new behaviour, and `CLAUDE.md`
   still describes the architecture accurately.
8. **Guardrails and hygiene.** Lint passes (once there is lint) and the
   warning cap did not rise. No new dependency arrives without a line in the
   intent's `plan.md` saying why. No secret, token or user data is
   committed, including in fixtures and logs. No user- or model-supplied
   text reaches a shell, `eval`, SQL, or HTML unescaped.
9. **Repository-specific footguns.** This list grows from findings: when a
   class of bug recurs, name it here so every later review looks for it.
   - *Provider libraries restrict sampling parameters per model.*
     langchain-anthropic refuses a non-default `temperature`, `top_p` or
     `top_k` for `claude-sonnet-5-5`, and the anthropic SDK 2.18.0 has no
     `temperature` parameter at all. A change to model settings or a model
     name needs a test that builds the request payload offline (found in
     §4's live check and §6 round 4).
10. **Architecture** (`docs/architecture.md`). Judge the principles marked
    *Judged* there against the plan's "Where this goes" section and the
    diff. Don't restate the principles; cite them by number. The dependency
    principle stays in pass 8, and the *Enforced* ones are failures of lint,
    tests or `check:intent` (the size budget), not of this pass. A plan
    without "Where this goes" is judged on the diff alone. Finding kinds: a
    wrong layer, a misplaced module, or duplication of existing code is
    **"Needs rework:"**; a real trade-off, a new exception or a new layer is
    **"Needs decision:"**, and belongs in `docs/architecture.md`. When the
    intent has a `konmari.md`, check it too: its commits stay within the
    KonMari reach (the diff's lines and what they duplicate, and lowering the
    ceiling of a budgeted file it shrank), change no test assertion and add
    no dependency; its `outcome:` matches the commits; what it left is
    recorded. Report the pass as `not run` if `docs/architecture.md` is
    missing.

**Finding or nit.** A finding is something that is wrong, unproven, or will
mislead the next person: a spec deviation, a surviving mutant, a stale
number. Style preferences, naming taste and "could be shorter" are nits:
leave them out, or put them in one line at the end.

Severities:
- **CRITICAL**: leaks data or credentials, sends something wrong to a
  user, or loses data.
- **HIGH**: wrong behaviour, or behaviour the tests don't prove.
- **MEDIUM**: correct but fragile, or misleading docs.
- **LOW**: stale docs, or something minor.

## The report — `intents/<id>-<slug>/review.md`

The report is structured so that `/grid` can count verdicts without a
separate store.

```markdown
<!-- generated-by: mediathek-assistant/review@<version> -->
# §<id> review — <title>

verdict: attest | escalate | rework
tier: automated | attested | reviewed
reviewed-commit: <hash>
round: <n>
sampled: no
run: auto | manual
live-check: owed | not-needed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| … | … | findings (2) |

## Type check
<output of npm run check:intent>

## Findings
- **HIGH** `src/foo.ts:42` — <what is wrong>. Needs rework: <minimal fix>.
- **MEDIUM** `scripts/foo.mjs:9` — <…>. Needs decision: <the choice>.
- **LOW** `README.md:12` — <…>. Worth a look.

## Not checked
- <what this run could not assess, and why. Be specific: this list is the
  harness backlog>

## Live check
- owed: <rule 1, 2 or 3 from "Live checks", and which Not-checked item>
- steps: <command> → <input or fixture> → <what to do>
- you should see: <the observable result>
<!-- or, when not needed: "not needed — <why>" -->

## Verified myself vs. taken on trust
- <which commands actually ran, with results>
```

`run:` says how the change was driven: `auto` when `/auto` called the
review, otherwise `manual`.

A finding that needs rework says which kind. **"Needs rework:"** is
mechanical: the spec, the plan or a test determines the fix. **"Needs
decision:"** names the choice: the fix picks between behaviours, or changes
what the spec or plan says. Both give the verdict `rework`; an auto run
resumes the implementer on the first kind only and stops for the owner on
the second.

Verdicts:
- `attest`: no findings that need rework. Approve if you agree.
- `rework`: lists what must change. The implementer fixes it and `/review`
  runs again.
- `escalate`: routes the change to the Reviewed tier.

Each new round increments `round` and updates the file in place:
- the current round's header and report go at the top;
- earlier rounds move below a `# Round N (history)` heading, with their
  header fields turned into list items, so the scan reads only the current
  verdict;
- each round's findings stay listed with their resolution.
