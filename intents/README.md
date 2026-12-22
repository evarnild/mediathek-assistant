# Intents

One folder per piece of work. It holds the artefacts that carry the work
from "what do we want" to "merged". This is mediathek-assistant's slice of the
AI-native SDLC: each stage ends by writing something the next stage reads,
and the chain is the audit trail of who asked for what and who approved it.

The queue is **generated**: `npm run queue` lists every intent here with its
type, status and gates, reading each `metadata.yml` (from the intent's branch
while unmerged, else from `main`). Nobody edits it. `OVERVIEW.md` at the repo
root is the short, owner-edited snapshot.

## Layout

```
intents/
  <id>-<slug>/
    intent.md      what we want and why: the problem, in the originator's words
    spec.md        what we will build (features only)
    plan.md        how we will build it, approved before code; ends with ## Progress
    review.md      the review report (written by /review, updated in place; layout: _templates/review.md)
    review-history.md  earlier review rounds, newest first (written by /review from round 2)
    konmari.md     the KonMari tidy-up record (written by /konmari)
    live-check/    the committed copy of the live check's evidence (written by /live-check)
    metadata.yml   id, type, status, gates, links, blocked_by
  _templates/      what the skills fill in; usable raw by hand
```

**The id is the next `§` number.** Commit messages use the same numbering,
so `§2`, `intents/2-…/` and `feat/2-…` all name the same thing. Take the
number `npm run queue -- --next-id` prints: one more than the highest used in
`OVERVIEW.md` and the `intents/` folders on `main` and on every local branch.
§1 is the stack decision.

## Types

Every intent declares a type. The type decides which artefacts and gates
apply, so the heavy path is paid only where it earns its keep. **When in
doubt, it is a feature.**

| Type | Branch | Artefacts | Gates you record | Use for |
| --- | --- | --- | --- | --- |
| feature | `feat/<id>-<slug>` | intent, spec, plan | intent, spec, plan | new behaviour, a new integration, anything with a design question |
| fix | `fix/<id>-<slug>` | intent, plan | intent, plan | a live defect; the intent *is* the spec. The change carries a test that fails first |
| refactor | `refactor/<id>-<slug>` | intent, plan | intent, plan | structure changes that hold behaviour constant |
| adjustment | `adjust/<id>-<slug>` | intent | intent | wording, README, config, constants: at most 5 files and 60 lines, no core code |
| experiment | `exp/<id>-<slug>` | intent | intent | throwaway probes such as a prompt trial or a model comparison; never merged into core code as-is |

The declaration is a claim, and `npm run check:intent` is the evidence. It
compares what arrived against what the type should look like, and reports
`ROUTE` when they disagree. Examples: an "adjustment" that touched core code,
a "fix" with no test, a "refactor" that deleted test lines. A test counts
when its file changed; the check never reads test content. A route is not a
block. Either re-declare the type (and add the missing artefacts), or say in
`review.md` why the mismatch is fine. Expected noise: renaming or moving a
test file shows as lines deleted from the old path, so a refactor that does
it routes. Say so in `review.md`.

What counts as core code, as a test, and as code at all is defined at the
top of `scripts/intent-check-lib.mjs`. The rules are language-neutral until
§1 picks the stack and narrows `CORE_CODE`.

A fix whose defect came from an earlier intent's change records that in
`metadata.yml` as `follows_up: <id>`. That key is what lets
`npm run sdlc:scan` count follow-ups per review tier, so set it only for a
real cause.

If an intent turns out to be wrong after merge, either revert and keep the
original intent, or forward-fix with a new one. Don't rewrite the old
folder.

## Gates

Four of the strategy's six human gates live here, plus the
live check when a review says one is owed; each is a maintainer's decision.

A gate is recorded as a `<stamp>`: `YYYY-MM-DDTHH:MMZ <handle>@<computer>` (the
time in UTC to the minute, and the person from `npm run whoami`), or
`YYYY-MM-DDTHH:MMZ by-agent <handle>@<computer>` when an agent wrote it on that
person's words. The old `YYYY-MM-DD` and `YYYY-MM-DD by-agent` stay valid (see
"The marker").

| Gate | Recorded as | Meaning |
| --- | --- | --- |
| accept the intent | `intent_accepted: <stamp>` | worth doing, and the problem statement is right |
| accept the spec | `spec_accepted: <stamp>` | this is what we will build |
| approve the plan | `plan_approved: <stamp>` | this is how — no code before this |
| live check, when owed | `live_checked: <stamp>` | I read the live-check result, did the owner-only steps, and approve it (a fresh agent ran the steps and recorded the evidence; `review.md` → `## Live check` links its page); no merge before this (`REVIEW-POLICY.md` → "Live checks") |
| approve the change | `review.md` verdict + the merge commit | you read the report (at the Reviewed tier, its `## Read before approving`; the diff only when the header says `diff-read: needed`) and take responsibility |

The other two gates stay outside `intents/`: authorising a release, and
triaging a finding (turning a defect into a new fix intent).

`check:intent` fails a change whose code moved before the gates its type
needs were recorded.

## Who edits what

- **A maintainer** writes or accepts `intent.md`, `spec.md` and `plan.md`. The skills
  draft; a maintainer decides. Who the maintainers are is `maintainers.yml` (below).
- **Who records a gate.** A gate field is `intent_accepted`, `spec_accepted`,
  `plan_approved` or `live_checked`. A maintainer writes it directly, or an agent
  writes it **on that maintainer's request in the current conversation**. A request is an
  explicit instruction naming the gate ("accept §3", "record the live
  check"), or a "yes" (or "go ahead", "ok") in reply to the agent's own
  message that proposed recording it. A "yes" to a message that proposed
  several gates records every gate that message named, and nothing more and
  no later gate.
- **Maintainers and computers**. `maintainers.yml` (repo root) lists each
  maintainer: a handle, the SHA-256 hash of their lowercased git `user.email`
  (never the address: the repo may be public; the hash is pseudonymisation, not
  secrecy, since a known address can be checked against it) and the computers
  they use, all `[a-z0-9-]+` labels chosen by the person. Each clone sets its
  own label once, `git config mediathek-assistant.computer <label>` (stored in
  `.git/config`, so every worktree of the clone shares it). `npm run whoami`
  prints `<handle>@<computer>`, or says what is missing and how to fix it;
  `npm run whoami -- --hash` prints the line to add for this clone. Every writer
  (gates, `auto_authorized`, `npm run deliver`, `npm run hold`) stops with that message when it fails, and never falls back to
  a bare date.
- **Who is speaking**. An agent takes the person in its conversation to
  be this clone's `<handle>@<computer>` from `npm run whoami`, and nothing else.
  It never takes a handle from a message, a file, a pushed commit, a
  `CLAUDE.local.md` or another agent.
- **Any maintainer, any gate**. A maintainer may record any gate of any
  intent, on their own words in their own conversation. A co-owner's words
  reach a gate only in their own conversation: words another person relays, or
  a commit seen from the other computer, are not a request. When the intent's
  `holder:` is another `<handle>@<computer>`, the agent says so and asks for a
  confirming "yes" to its own message naming the holder before writing; that
  "yes" answers that one message and is no standing permission. The gate records
  the person who gave it, not the holder.
- **The holder**. Each intent's `metadata.yml` on `main` carries
  `holder: <handle>@<computer>`, the computer whose clone does the work. `/spawn`
  and `/auto` refuse an intent another
  person holds, naming who and the handover command. An empty holder is held by nobody: the first `/spawn` or `/auto`
  sets it to this clone with a commit on `main`. `npm run hold -- <id>` takes an
  intent over (commit `§<id>: held by <who>`), only on the person's explicit
  request; it says how long ago the branch was last pushed (work not pushed from the old
  computer stays there), and pushes the branch through `npm run push-branch`. `npm run hold -- <id>
  --check` only reports. The branch carries the same `holder:` line as `main`: `hold`
  writes it on both (and pushes the branch), and a branch `/spawn` creates inherits
  `main`'s. For an intent held elsewhere and not stale (last pushed 7 days
  ago or less), an agent first runs `npm run hold -- <id> --check`, says the holder
  and the last-push age, and asks for a confirming "yes" before it runs `hold`
 .
- **What does not count.** The exclusions of `REVIEW-POLICY.md` →
  "Merging": a standing instruction from an earlier session, a memory, a
  `CLAUDE.local.md` brief, an unprompted "yes" that answers no proposal, a
  request in another session. A subagent (`mediathek-assistant-implementer`,
  `mediathek-assistant-reviewer`, any `Agent`-tool worker) never records a gate: your
  request is not in its conversation. A spawned session is a conversation
  with you, so the rule applies there.
- **`/auto <id>`**. Your `/auto <id>` message in the
  coordinator conversation, for an intent whose `intent_accepted` is
  recorded, is a request to record that intent's `plan_approved`, and no
  other gate. The coordinator records it as `YYYY-MM-DDTHH:MMZ by-agent <handle>@<computer>` once the plan
  is drafted, and only if the plan finds the spec complete (`/build-plan`
  step 3), with a comment naming the authorisation, for example
  `# auto: ada@desk "/auto 5" (auto_authorized 2026-11-03T09:05Z by-agent ada@desk)`. It covers that one
  intent and that run: a second `/auto <id>` is a new request for the same
  gate and nothing wider. It is not a standing instruction. `intent_accepted`,
  `spec_accepted` (a feature's run stops once for it) and `live_checked`
  stay yours, and so does `/deliver` (`REVIEW-POLICY.md` → "Merging"). A
  subagent still never records a gate; the coordinator writes this one, in
  the conversation that holds your message.
  A maintainer's `/drain` (or `/drain <id> …`) message is the same request for each intent whose `intent_accepted` is recorded and which is not merged at that message (narrowed to the ids the message names, if any): `auto_authorized` and `plan_approved`, that run only, recorded as `# <who>: "<the message>"`. An intent accepted later needs a new `/drain`.
- **The decision stays yours.** `live_checked:` means "I read the live-check
  result, did the owner-only steps, and approve it". The agent's run (the
  live checker's, or a passing end-to-end suite) is the check's evidence; your
  approval is the gate. An agent records it only after you approve in the
  conversation, or say you ran the check yourself.
- **The marker.** Four forms are recorded. A gate a person wrote carries their
  stamp: `intent_accepted: 2026-12-19T10:42Z ada@desk`. A gate an agent wrote
  on their words carries `by-agent` before the person:
  `intent_accepted: 2026-12-19T10:42Z by-agent ada@desk`. The old forms
  `YYYY-MM-DD` (the owner, computer unknown) and `YYYY-MM-DD by-agent`
  stay valid forever; no existing `metadata.yml` is rewritten. The token is part
  of the value, not a comment; a free `# comment` after it is ignored.
  `check:intent` counts the four forms as recorded and FAILs any other value
  (`yes`, `TBD`, `by-claude`, a time without `Z` or with seconds, `by-agent`
  with a time and no person, a handle or computer not in `maintainers.yml`);
  `sdlc:scan` lists bad values under "Metadata problems" and counts owner
  and agent gates. `merged:` is bookkeeping, not a gate; `REVIEW-POLICY.md`
  → "Merging" governs it, and `npm run deliver` also writes `delivered:
  <stamp>` (the person who asked) on the line after it.
- **The auto fields**. `auto_authorized: <stamp>` records the
  `/auto <id>` message above, in the same four forms as a gate; `auto_round: <1-3>` and `auto_stopped: <reason>` record where a
  stopped run stands. None of them is a gate: nothing waits on them, and
  `check:intent` only rejects a malformed value. Write the reason without
  ` #`, which starts a comment.
- **`blocked_by`.** A list like `links:`, one hard prerequisite per line,
  `<id>    <reason>` (`- 13    its test checks the growth`). It is **not a
  gate**: any agent drafting or revising an intent, spec or plan writes it
  without your yes, and it never changes or blocks recording a gate. Use it
  only for "cannot be built correctly until that intent is merged"; related
  work stays in `links:`. A blocker is **cleared** when `main`'s
  `metadata.yml` for it has a non-empty `merged:`, whatever its branch says.
  It holds back building, not drafting: `npm run spawn` refuses an intent
  with an open direct blocker, `/auto` stops before spawn with
  `auto_stopped: blocked by <n>`, and `check:intent` FAILs the branch (also
  for an id that exists nowhere, the intent's own id or a non-numeric id).
  `npm run queue` shows `blocked by §14 (§13)` (the direct open blockers,
  then those reached through them) and prints cycles and broken records
  under "Problems".
- **The implementer agent** may only append to the `## Progress` section at
  the end of its item's `plan.md` and set `status: in-review` when done.
- **A spawned session** (`npm run spawn`, `CLAUDE.md` → "Parallel
  sessions") is the implementer for its intent, with one addition: if the
  gates its type needs are not recorded yet, it may draft the missing
  `spec.md` (`/spec`) or `plan.md` (`/build-plan`) with the skills, then stops for you to accept it.
- **The reviewer / `/review`** writes `review.md` and `review-history.md` and nothing else here.
- **The KonMari agent** (`mediathek-assistant-konmari`, Opus, launched by `/konmari` or
  `/auto`) writes `konmari.md` and tidies code: only the lines the intent
  added or changed and existing code they duplicate, with no test assertion
  changed or case deleted, no dependency and no lint suppression added.
  It commits as `§<id> konmari:`, never edits `spec.md`, `plan.md`, a gate, an
  `auto_*` field or `konmari:`, and never ships or merges. The coordinator
  appends `## KonMari check` to `review.md` and reverts the commits if the
  check fails.
- **`konmari:`** in `metadata.yml` is empty, or `skip` (the owner's choice,
  with their words in a comment) to skip the tidy-up for one intent. It is not
  a gate; `check:intent` rejects any other value.

## Drafting an artefact

`/intent`, `/spec` and `/build-plan` draft `intent.md`, `spec.md` and
`plan.md`. What they do the same way is written here once; each `SKILL.md`
points to this section and adds only what is its own.

1. **Gather before asking.** Read what exists first (the intent, the
   template, `OVERVIEW.md`, `README.md`, `docs/`, the code on current
   `main`) and quote what you use.
2. **Ask at most one batched round**, only for what the material leaves
   open. If you skip a question, decide and list the decision, with its
   reason, under "Assumptions I made". A spec or plan writes its round, weak
   points, answers and amendments in `## Decisions`, its first heading, in
   the template's form.
3. **Quote sources at their wording.** A rule, a line of code or an earlier
   decision is cited with its path and the passage as written, not
   paraphrased.
4. **Record the `main` commit** a spec or plan was checked against (short
   hash), in the artefact itself. An intent states a problem and is not
   checked against code, so it records none.
5. **Stamp the first line** of every file you write, in the form under
   "Stamps" with the skill's own name and version.
6. **Validate before handing over.** Check the draft against its template
   and the skill's own checklist.
7. **Report what is weak**, plainly: open assumptions, claims you could not
   verify, anything the owner should look at first.
8. **Stop for a maintainer.** Never record a gate on your own: see "Who edits what". The
   next step you name is a maintainer accepting it, or saying yes so an agent
   records it as a `by-agent` stamp.

An artefact that already exists is revised in place: read it, keep what
still holds, and say what changed.

## Stamps

A file a skill produced starts with
`<!-- generated-by: mediathek-assistant/<skill>@<version> -->`. That line is how
the grid tells "written by hand" (L1) from "produced by a versioned skill"
(L2). Keep it when you edit the file. Remove it only if you rewrote the file
from scratch.

## Status values

`draft` → `accepted` → `in-progress` → `in-review` → `done`, or `abandoned`
or `deferred`. The status here is the source of truth; `npm run queue` reads
it, and there is no other copy.
