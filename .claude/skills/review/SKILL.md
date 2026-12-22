---
name: review
description: Run mediathek-assistant's review policy against a branch and write the review report (intents/<id>-<slug>/review.md) with passes, findings, a Not-checked section and an attest/escalate/rework verdict. Use before merging any mediathek-assistant branch into main, or to re-review after rework. Invoke as /review [branch].
metadata:
  owner: eric.varnild
  version: 0.5.0
  scope: repository
  status: experimental
  review-tier: reviewed
  ported-from: heraklios/review@0.2.0
---

# /review — the agentic review before you merge

`REVIEW-POLICY.md` is the policy, and this skill is how to run it. Read the
policy first, every time: it changes, and the version you remember may not
be current.

Stamp: put `<!-- generated-by: mediathek-assistant/review@0.5.0 -->` as the first
line of `review.md`.

## 0. Orient

- **Branch:** the argument, or else the current branch. Run
  `git rev-parse HEAD`, `git branch --show-current` and `git worktree list`.
- **Where to work:** if the branch is checked out in another worktree,
  review it there, or use `git checkout --detach <branch>` in a scratch
  worktree. Never `git checkout` in the main checkout: another session may
  be working there.
- **Read-only:** no commits, resets, stashes, merges, or edits to code. The
  only files you write are `review.md` and `review-history.md`.
- **The intent:** find `intents/<id>-*/` from the branch id. Read
  `intent.md`, `spec.md` (if any), `plan.md` including `## Progress`,
  `metadata.yml`, and any previous `review.md`. If there is one, this run is
  round n+1: round n moves to `review-history.md`, newest first, under
  `# Round <n> (history)`, with its header fields as list items (`- verdict:
  rework`) and its text verbatim, and `review.md` keeps one line per round
  under `## Earlier rounds` (the policy's "Earlier rounds").
  `review-history.md` starts with this skill's stamp line.

For a substantial branch, delegate the passes to the `mediathek-assistant-reviewer`
agent, giving it this skill's instructions and the policy, then assemble its
output into the report. Do not trust an implementer's self-report, and do
not trust a sub-agent's either: re-run the commands whose results you quote.

## 1. Mechanical checks first

```bash
npm run verify          # must be green
npm run check:intent    # PASS / ROUTE / FAIL; paste the output
```

A red `verify` or a FAIL type check means an immediate `rework` verdict.
Still run the remaining passes you can, so that one round catches as much as
possible.

**One exception:** a FAIL whose only error is "A live check is owed and not
recorded" (set by an earlier round) is the owner's to clear, not rework. Note
it and carry on.

## 2. Decide the tier

Apply the policy's three inputs in order: the path table, then
`review_tier` and type in the metadata, then this run's findings. Write down
which input set the tier. Never lower a tier.

## 3. Run the passes

Run all ten passes from `REVIEW-POLICY.md`, in order. For each, record
`pass`, `findings (n)`, or `not run — <why>`.

Pass 4 (mutations) is the expensive one, and the one that matters most:
- make one mutation per changed behavioural line, and run the full suite for
  each;
- back up and restore files yourself (never `git checkout --`);
- end with `git status --short` clean.

## 4. Write `review.md`

Exactly the layout of `intents/_templates/review.md` (`REVIEW-POLICY.md` →
"The report" points to it), in this order: the stamp, the title, the three
plain lines (`**What changed.**`, `**Verdict.**` in the template's words,
`**You.**`, each one line starting with `**`), the header fields, then
`## Findings`, `## The change`, `## Read before approving`, `## Live check`,
`## Not checked`, `## Earlier rounds` (round 2 on), a blank line, a `---`
line and `Evidence: what the verdict rests on.`, then `## Passes`,
`## Type check`, `## Mutants` (one row per mutant, survivors first) and
`## Verified myself vs. taken on trust`. `## KonMari check` comes after that
last one, appended by `/konmari`; `/review` never writes that heading. Rules:

- **Findings** (``**F<n> · <SEVERITY>** `file:line` — <what is wrong>.``) carry
  severity, `file:line`, what is wrong, and either
  "Needs rework: <minimal fix>" (mechanical: the spec, the plan or a test
  determines the fix), "Needs decision:" with options `a) …`, `b) …` and a
  one-line `Recommend <letter>: <reason>` (the fix picks between
  behaviours, or changes what the spec or plan says) or "Worth a look". When
  unsure, write "Needs decision:": a wrong "Needs rework:" lets an auto run
  decide for the owner.
- **Not checked** is honest and specific — untested paths, behaviour that
  depends on a live model or external API, mutants you didn't run and why. An empty Not-checked section is almost always wrong.
- **Verified myself vs. taken on trust** lists the commands you actually ran
  with their results.
- **`## The change`** (every report, after `## Findings`): per changed
  file or group, what it does now that it did not before, in plain words,
  with the spec B or AC (or plan step) it serves. A file you cannot tie to
  one is a pass-1 finding.
- **`## Read before approving`** (required on the Reviewed tier, optional on
  Attested): quote, inline and as the diff has them (file and line range,
  no tidying), every hunk touching a Reviewed path (for a generated file,
  a summary of what changed) and the hunk that
  fixed each HIGH or CRITICAL finding of the run, each followed by one or two
  sentences: what it does and why it is right (the test, or the rule or
  policy text it implements). **The second reading:** on the Reviewed
  tier, **the coordinator launches it** (the `mediathek-assistant-reviewer` agent has no
  tool to launch an agent, so a reviewer agent writing this report leaves the
  answers to the coordinator, who adds them when it writes `review.md`, in a
  manual `/review` and in `/auto` step 5.4 alike): a fresh `mediathek-assistant-reviewer`
  that has not seen the first report, given only those hunks, the spec and the
  plan; ask it only whether each hunk is correct and complete. Record each
  answer under its hunk
  ("second reading: agrees" or its objection). An objection is a finding of
  the round, "Needs rework:" or "Needs decision:" like any other.
- **`diff-read:`** (header line): `not-needed`, or `needed — <reason>`
  for the rare change you cannot make reviewable through the report: the risk
  is spread over more hunks than can usefully be quoted (more than about
  ten), or it is a redesign whose correctness is the whole shape. Never set
  it to pass an open finding on to the owner.
- **Verdict:** `rework` if any finding needs rework; else `escalate` if the
  tier is Reviewed (meaning: read `## Read before approving`; with
  `diff-read: needed`, also read the diff); else `attest`.
- **`live-check:`** — decide it after the passes, by the three rules in
  `REVIEW-POLICY.md` → "Live checks" (paths; `.claude/settings.json`; a
  runtime-only Not-checked item). When `owed`, the `## Live check` section
  gives steps a fresh agent can follow without asking: the exact command and
  port, the input or fixture, what to do, and what they
  should see. Tag each step: `agent` (the evidence settles it),
  `agent, owner judges` (how it looks or moves) or `owner only — <reason>`
  (only for the reasons in the policy's "What only you can do"). When
  `not-needed`, one line saying why. `/live-check` runs the steps later; if
  you ran the thing yourself, list what you saw under "Verified myself".
  That is evidence, not the gate: you never write `live_checked:` unless the
  owner asks you to, after approving the live-check result.
  **An end-to-end suite**, once the project has one, is the one exception the
  policy allows: if the check is owed by the path rule alone, a named scenario
  already covers the changed behaviour, the change is neither new nor visual,
  and your own run of the suite passed, set `not-needed` and name the scenario
  and the run.
  A failing scenario is a finding.
- `run:` — `auto` when `/auto` called this review (its brief says so),
  otherwise `manual`.
- `sampled:` — run `npm run sdlc:scan -- --sample-due <run> --exclude <id>`
  (this review's run kind and intent id). It counts the approved reviews
  (`attest` and `escalate`, both tiers) of that run kind in
  `intents/*/review.md`, leaving this intent out and skipping any with
  `diff-read: needed`: every 5th manual change and every 3rd auto-run change
  is due. When it prints `sampled: yes` (and only if the verdict is
  `attest` or `escalate` and `diff-read:` is `not-needed`), set `sampled: yes`
  and tell the user a post-merge full read is due. When they report that
  read, the coordinator records `sample-result: clean` or `sample-result:
  found — <what>` in that intent's `review.md` on `main`, committed as
  `§<id>: sampled read recorded`.

Write nothing but `review.md` and `review-history.md`. Whoever commits `review.md` (`/auto` step 5, or the coordinator) then runs `npm run push-branch -- <id>`; this skill itself never pushes. The implementer sets `status: in-review`; if
it is still something else, say so in the report rather than fixing it.

## 5. Tell the user

One short block: verdict, tier and why, counts of findings by severity, the
top finding if any, the Not-checked headline, "live check owed: <one-line
summary>" when it is, and what they do next — "read the report and merge",
"read `## Read before approving`, then merge" (Reviewed), "read the diff"
(only with `diff-read: needed`), or "rework, then /review again". A live
check owed comes before the merge: "run `/live-check <id>`, approve its
result, record `live_checked:`, then merge". If they ask you to merge, use `/deliver <id>`,
which applies `REVIEW-POLICY.md` → "Merging" (its preconditions, then `verify` on `main`
and the bookkeeping).
