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

**The owner reads the report, not the diff, at every tier.** The tiers
decide how much the agents do, not whether you read code at merge. A Reviewed
change gets more from the agents instead of a read from you: the report
quotes every risky hunk under `## Read before approving`, and a second,
fresh reader checks each one. The paths that ask for Reviewed (this file,
the kit's enforcement, the skills, whatever §1 adds) are the ones where a mistake costs
most, so they get that extra care, not a lighter one. The one exception is a
report whose header says `diff-read: needed — <reason>`: see "What `escalate`
means" at the end of "The report".

| Tier | What happens | What you do | Paths / changes |
| --- | --- | --- | --- |
| **Automated** | `npm run verify` and `npm run check:intent` are green, then merge | nothing beyond merging | `intents/**` artefacts only; `docs/**`; `README.md` wording |
| **Attested** | `/review` runs every pass and writes `review.md` | read the report, not the diff; if you agree with its scope, merge | `src/**` not listed below, tests-only changes, `scripts/**` not listed below, build config |
| **Reviewed** | the same report, plus `## Read before approving`: every risky hunk quoted, each with a second reading by a fresh reviewer | read the report, including `## Read before approving`, then merge; no diff read unless the header says `diff-read: needed` | this file; the kit's enforcement (`scripts/intent-check-lib.mjs`, `scripts/check-intent.mjs`, and the merge preconditions in `scripts/deliver-lib.mjs`, `scripts/deliver.mjs`, and the one push an agent may make, `scripts/push-branch-lib.mjs`, `scripts/push-branch.mjs`); `maintainers.yml`; lint guardrails once they exist (a config change that loosens a rule, a raised or removed warning cap, a new disable comment in `src/`); `.claude/agents/**`, `.codex/agents/**`, `.claude/skills/**`; `.claude/settings.json` and the hook script it runs, `scripts/session-event.mjs` (they run in every session); **and these product paths:** prompts and agent instructions (`src/mediathek/prompts/**`, the judge's rubric in `evals/judge.py`), text sent to an external system without a human in between (`src/mediathek/api.py`, queries to MediathekViewWeb; `src/mediathek/tracing.py`, questions and answers to Langfuse), credential handling (`src/mediathek/config.py`, `.env.example`), and personal data (none is stored; a change that starts storing it is Reviewed and adds its paths here). **By meaning, as a backstop for anything those paths miss:** model prompts and agent instructions the product ships, anything that sends text to a user or an external system without a human in between, credential handling, and storage or logging of users' personal data |

**Approving means:** "I read the report and the hunks it quotes, I accept its
scope — including the Not-checked list — and I take responsibility for this
change." If in doubt, read the code; nothing stops you. The AI missing
something is not a defence.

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

- **Sampling.** Every fifth approved manual change, and every third approved
  auto-run change (a review whose header says `run: auto`; the two kinds are
  counted separately, and a review with no `run:` line counts as manual),
  gets a full diff read by you after merge. "Approved" counts attested and
  reviewed changes together (`attest` and `escalate` verdicts); a
  change whose header says `diff-read: needed` already had its read and is
  not counted. Volume here is low, so a 1-in-20 rate would never fire, and an
  auto run has no owner prompt between its steps, hence 1 in 3. `npm run sdlc:scan -- --sample-due <auto|manual>
  --exclude <id>` says whether the change under review is the one. Mark it
  `sampled: yes` in its `review.md`. Anything you find that the checker
  missed is a defect in the checker: add a pass or a rule here, or move the
  path to Reviewed.
- **A sampled read records what it found.** When you report a
  sampled read, the coordinator writes a header line `sample-result: clean`
  or `sample-result: found — <what>` in that intent's `review.md` on `main`
  (committed as `§<id>: sampled read recorded`; `npm run sdlc:scan` lists
  them). A defect found opens a fix intent with `follows_up: <id>`, as
  before. A sampled read is not a gate.
- **Quality per tier.** `npm run sdlc:scan` (and so `/grid`) counts, per
  tier and per run kind (`auto` | `manual`), follow-up fixes — fix intents whose `follows_up:` names the
  intent whose change caused the defect, which `/intent` sets when the cause
  is known — and
  reverts whose subject names the reverted `§`. If attested changes need
  follow-ups more often than reviewed ones, the boundary is wrong — move it.
- **Time-to-approve is not tracked.** Fast approval is not the goal.

## Live checks

Some behaviour only shows when the thing runs. A **live check** is a run of
the product (a UI, a command, an agent against a sandboxed conversation, a hook
in a real session): done by a fresh `mediathek-assistant-live-checker` agent, which
records evidence, and **approved by you** before the merge.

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
  scenario and the run, and no live check runs at all. Anything else stays
  `owed`. You can always set it
  back to `owed`; at the Attested tier that is part of reading the report.
- **What the report says.** When owed, `## Live check` lists concrete
  steps: the command (and the worktree's port), the input or fixture to start
  from, what to do, what you should see. When not
  needed, one line saying why. Each step carries one tag:
  - `agent`: the agent does it and the evidence settles it (a text, a state,
    a refusal, a file, an exit code);
  - `agent, owner judges`: the agent does it and records it; you judge the
    evidence (how it looks or moves: "acceptably sharp", "smooth", "reads naturally");
  - `owner only`, with its reason (next bullet).
- **What only you can do.** A step is `owner only` when it needs: an
  interactive Claude Code session, its permission prompts or its hooks as
  they fire in that session; your own settings or machine state outside the
  repo and its worktrees (`~/.claude/settings.json`, other installed
  programs); launching a real Claude session, in any checkout; a real account,
  credential or external system the agent has no sandbox for; a
  judgement you, having seen the evidence, say the evidence cannot settle; or
  anything outside the agent's safety rules (below). Everything else is the
  agent's.
- **Who runs it.** `/live-check <id>` (coordinator only; `/auto` calls it)
  launches a fresh `mediathek-assistant-live-checker`. Its brief holds only: the
  intent's `spec.md` acceptance criteria (or, if the spec has none, `intent.md`'s
  outcome), `review.md`'s `## Live check` section, the worktree path and its
  dev port, the commit to check and the evidence folder. It is told not to
  read the diff, `plan.md`, `konmari.md` or the rest of `review.md`, and it
  never edits the worktree's tracked files. It starts the product itself
  and drives it from outside the repo (a UI with a scratch browser script; a
  step that is a command, by running the command). It runs after the KonMari
  step, so it checks the tidied code, and alone: heavy steps are staggered.
- **What it records.** Per step: the tag, what it did, what it saw, `pass`,
  `fail` or `not done (owner only)`, and the evidence: at least one
  screenshot per `agent` step that shows something on screen, and a
  recording for every step about motion or timing. The files live in
  `../mediathek-assistant-wt/live-checks/<id>-r<round>/`, outside the repo, with a
  short `result.md`. They are not committed as they are: the coordinator
  commits a copy (see below), so the other maintainer can read what they
  approve.
  `npm run deliver` deletes the folder when the intent is delivered; anything
  else worth keeping is copied into the repo first (under `docs/`).
  The coordinator's fallback evidence page (no artifacts server) is not in
  that folder either: it is committed under `intents/<id>-<slug>/live-check/`.
- **Its safety rules.** Those of `/auto` step 10, plus: it never touches
  real user data or a live external system; never pushes from any checkout, and sets a clone's
  push URL to `DISABLED` before anything else; never launches a Claude
  session; never edits `~/.claude/` or any settings outside the clone; never
  records a gate; stops only the processes it started.
- **The coordinator publishes the result.** It re-runs at least one `fail`
  step and one `pass` step itself, to check the agent's account (a mismatch
  is the `live check mismatch` stop). It then publishes a **private** page: the
  intent, the commit checked, one block per step (tag, who did it, what was
  done, what was seen, result, screenshots and recordings), and the
  owner-only steps with their instructions. It writes the summary into
  `review.md`'s `## Live check` (a `result:` line, one line per step with its
  tag and result, the page link) and commits it on the branch, on top of the
  reviewed commit. The same commit carries a **committed copy of the
  evidence** in the intent folder : `live-check/result.md` (the
  agent's account, local paths replaced by `<worktrees>` and `<home>`) and the
  fewest screenshots that show each judged step, scaled to at most 1280 px
  wide, as `live-check/step-<n>-<what>.png`, at most 3 MB in all. `## Live
  check` links them by relative path beside the private page's link.
  Recordings stay out. A private claude.ai page is private to the account that published it;
  the committed copy can be shared.
- **A failed step is a finding.** A step the agent marks `fail` and the
  coordinator's re-run confirms becomes a finding of the round: "Needs
  rework:" when an AC or the step's "you should see" says what is right,
  else "Needs decision:". A step the agent could not do for a reason outside
  "What only you can do" (the page would not load, a click could not be
  placed) is reported as `not done` with the reason and becomes an `owner
  only` step; it is not a defect.
- **Independence.** A fresh agent that sees only the
  spec and the steps is not a different mind,
  and this policy does not claim it is. It does not share the author's or the
  reviewer's reading of the diff, and you judge its evidence.
- **Who records it.** A maintainer approves the result, then `live_checked: <stamp>`
  goes in `metadata.yml`, like the other gates: written by that person (`YYYY-MM-DDTHH:MMZ <handle>@<computer>`), or by an
  agent on their words in the conversation (`YYYY-MM-DDTHH:MMZ by-agent
  <handle>@<computer>`, with the page link). Any maintainer may approve it,
  including one who did not hold the intent; they read the committed copy. When another person holds the intent, say so and get a confirming yes before recording (`intents/README.md` → "Any maintainer, any gate"). **`live_checked:` means: "I
  read the live-check result, did the owner-only steps, and approve it."** An
  agent's run is the check's evidence; your approval is the gate. If the
  evidence for an `agent, owner judges` step is not enough, say so and that
  step becomes `owner only`, to run yourself. If you find a defect, leave
  the date empty and send the change back to rework (or open a fix intent if
  the defect is out of scope).
- **Enforced.** `npm run check:intent` fails while the current review says
  `owed` and `live_checked:` holds no date. A live check does not
  change the verdict.

## Merging

An agent merges into `main`, pushes, deletes a branch or removes a worktree
**only when a maintainer explicitly asks for that action in the current
conversation**, never on its own initiative. One exception: "pushes"
does not cover the intent's own branch through `npm run push-branch -- <id>`
(never forced, never `main`, never another branch, never a raw `git push`),
which spawn, the coordinator and the implementer run as `CLAUDE.md` says. The
live checker still never pushes. A request covers the change it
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
     `review.md`, `review-history.md`, `metadata.yml`, `konmari.md` or a file
     under its own `live-check/` folder (`git log
     <reviewed-commit>..<branch>` with each commit's files): recording the
     review, the live check and its evidence happens on top of the reviewed commit,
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
bookkeeping: `merged:`, `delivered: <stamp>` (the person who asked, on the next
line) and `status: done` in `metadata.yml`; the bookkeeping commit's subject
names the same person. There is no queue row to move:
`npm run queue` is generated.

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

Structured so `/grid` can count verdicts without a separate store. The layout
is one file, `intents/_templates/review.md`: copy its headings, order and header
fields. Read in that order, a report opens in three plain lines (what
changed, the verdict in words, what you do next), then the header fields, then
the findings, the change, what to read before approving, the live check, what
was not checked and the one line per earlier round; below a `---` line comes
the evidence (passes, type check, mutants, what was verified myself against
what was taken on trust, and last the KonMari check, which `/konmari` appends
and `/review` never writes).

`run:` says how the change was driven: `auto` when `/auto` called the
review, otherwise `manual`.

`## The change` is on every report. `## Read before approving` is
required on the Reviewed tier: it quotes, inline, every hunk that
touches a Reviewed path (for a generated file, a summary
of what changed instead) and the hunk that fixed each HIGH or CRITICAL
finding of the run, each as the diff has it, with one or two sentences on
what it does and why it is right, and the answer of the second reading (by
a fresh `mediathek-assistant-reviewer` that has not seen the first report: "second
reading: agrees" or its objection, which is a finding of the round).
`diff-read: needed — <reason>` is for the rare change the reviewer cannot
make reviewable through the report: the risk is spread over more hunks than
can usefully be quoted (more than about ten), or the change is a redesign
whose correctness is the whole shape. It is never set to hand an open
finding to you: an open finding is a finding.

A finding that needs rework says which kind. **"Needs rework:"**
is mechanical: the spec, the plan or a test determines the fix. **"Needs
decision:"** names the choice: the fix picks between behaviours, or changes
what the spec or plan says. Both give the verdict `rework`; an auto run
resumes the implementer on the first kind only and stops for the owner on the
second.

`verdict: attest` means "no findings needing rework — approve if you agree".
`rework` lists what must change; the implementer fixes it and `/review` runs
again (`round` increments). The words each verdict is written in on the
report's `**Verdict.**` line are in the template's table.

**Earlier rounds**. When `/review` writes round n+1, round n moves
to `review-history.md` in the same folder (stamped by `/review`), newest first,
under `# Round <n> (history)`, with its header fields turned into list items
(`- verdict: rework`) and its text verbatim; `review.md` keeps one line per
round under `## Earlier rounds` (`- r<n>: <verdict> — F1 fixed, F2 decided b (<who>)`).
So the scan, `check:intent` and the merge check read only the current round. A finding keeps its
number in the round it was written in; a new round numbers its findings from F1.

**What `escalate` means.** `escalate` means "Reviewed tier, no
finding needs rework: read `## Read before approving`"; with `diff-read:
needed` it also means "read the diff", and `/auto` stops for that read.
Otherwise there is no diff read at merge.
