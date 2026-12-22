# §<id> plan — <title>

<!-- Aim for 350 lines or fewer, Verified included. -->

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md) (feature only)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Decisions

<!-- What you decide: one sentence naming the open items and the gate.
     Open items:   "Answer G1-G2 (or say all recommended), then `plan_approved`."
     Nothing open: "Nothing open: approve or say what to change." -->
What you decide: <Answer G1-G2 (or say all recommended), then `plan_approved`.>

### Gaps

<!-- Where the spec (or, for a fix or refactor, the intent) is silent or wrong.
     One item per gap, in this form; "None" when empty. Lines that depend on a
     gap are marked *(G<n>)* and written as if the recommendation is taken.
**G1. <gap>** (<the B, AC or subtask it decides>)
a) <option> · b) <option>
Recommend a: <reason, one line>
-->

**G1. <gap>** (<the B, AC or subtask it decides>)
a) <option> · b) <option>
Recommend a: <reason>

### Weak points

<What this plan cannot guarantee, or took on trust. "None" when empty.>

### Answers and amendments

<!-- An answer is one bullet; the item's Recommend line gains `→ taken: <letter>`:
- <YYYY-MM-DDTHH:MMZ> <handle>@<computer>: "<the words>" — G1 a
A non-recommended answer edits its *(G<n>)* lines before the plan is approved.
An amendment after approval is a bullet A<n>: who, when, the words, the source
and the B, AC or subtask changed; the changed line is edited in place and
marked *(A<n>)*. "None" when empty. -->
None.

## Goal

<One paragraph: what the change achieves, in terms of the intent's outcome.>

## Risks

<What could go wrong: the classes of bug this project has hit before (see
REVIEW-POLICY.md pass 9), tests that pass without proving the behaviour,
stale line citations, plus anything specific to this change.>

## Verified against the codebase

<!-- Only what a subtask or test cites: an entry with no subtask tag is dropped. -->
Re-read on `main` at `<short hash>`.

- `path:line` — <what is there> (S<n>)

## Where this goes

<Placement, against the principles in `docs/architecture.md`. Name:
- **Modules touched:** the existing files this change edits;
- **New modules:** each with its one-sentence job;
- **Why there:** the layer and principle that put it there (not in a large file that has a natural home elsewhere);
- **Budget lines:** only if a file over 500 lines must grow past its ceiling in `scripts/size-baseline.json`: `budget: <path> +<n>: <reason>` (at most +50 per intent).
"None" is a valid answer for each.>

## Subtasks

0. **Re-read.** On the branch's base, re-read every entry under "Verified against
   the codebase". Note a moved line in `## Progress`; a changed meaning stops
   (`spec or plan amendment needed`).
1. <Small, ordered, each independently committable.>

## Tests

<The test contract: edge cases, negative paths, error handling, async code,
integration boundaries (model calls, external APIs: faked or recorded, never
live in the suite). For a fix, the failing-first test. For each behavioural
line, which test would fail if it were mutated.>

## Validation

- `npm run verify` green
- `npm run check:intent` PASS (or ROUTE with a reason recorded in review.md)
- The end-to-end suite, once there is one, when the paths call for it
- Live check: <`owed (rule <1|2|3>)` with draft steps, each tagged `agent`, `agent, owner judges` or `owner only — <reason>`; or `not owed — <reason>`>

## Assumptions I made

<…>

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->
