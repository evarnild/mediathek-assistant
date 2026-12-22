---
name: drain
description: Carry every accepted, unmerged mediathek-assistant intent as far as it can go, several at once, and end with one inbox of what waits on a maintainer. Use only when a maintainer types /drain (or /drain <id> <id> ...) in the coordinator session. Invoke as /drain.
metadata:
  owner: eric.varnild
  version: 0.5.0
  scope: repository
  status: experimental
  review-tier: reviewed
---

# /drain: every open intent, as far as it can go

`/drain` runs `/auto`'s steps (`.claude/skills/auto/SKILL.md`) for each intent
that can move and gathers the stops that need a maintainer in one list. It adds
a loop and a scope to `/auto`. It does not change `/auto`'s steps, stops,
three-round cap, KonMari step or live-check step: **read that skill first and
follow it for each intent; this one does not copy it.** The decisions are
tested code: `scripts/drain-lib.mjs` (`drainScope`, `canMove`, `nextLaunches`),
`scripts/stops-lib.mjs` and `scripts/inbox-lib.mjs`.

## Read before approving

What a maintainer's `/drain` authorises, in the same words as `intents/README.md`
("Who edits what"), `CLAUDE.md` and `sdlc.md`:

> A maintainer's `/drain` (or `/drain <id> …`) message is the same request for each intent whose `intent_accepted` is recorded and which is not merged at that message (narrowed to the ids the message names, if any): `auto_authorized` and `plan_approved`, that run only, recorded as `# <who>: "<the message>"`. An intent accepted later needs a new `/drain`.

That is the whole authorisation. It is not a standing instruction, and it
covers no intent accepted after the message. These stay the maintainers', never
recorded or done without a maintainer's words naming them:

- `intent_accepted`, `spec_accepted` and `live_checked`;
- every `/deliver`, merge, push (except the intent's own branch through `npm run push-branch -- <id>`, never forced, never `main`, never another branch, never a raw `git push`), branch deletion, worktree removal and rebase
  of an intent branch (`npm run deliver` is never run, except
  `npm run deliver -- <id> --dry-run` at `/auto` step 8).

A subagent never records a gate: the coordinator writes the two this skill
allows, in this conversation. A feature's run still stops once for
`spec_accepted`.

## 0. Preconditions

As `/auto` step 0, without the id: you are the coordinator (the first entry of
`git worktree list`) and on `main`. Stop and say so if not.

Find `me` with `npm run whoami` (this clone's `<handle>@<computer>`; if it fails, stop with its message, as `/auto` step 0) and pass it
to `drainScope` and `canMove`. The drain honours `holder:` : an intent
another person holds is not in the scope, is never authorised or moved, and the
inbox lists it as `held by <who>` with `npm run hold -- <id>` (run on this
computer, on the explicit request of the maintainer taking it over). An unheld intent, or one held by `me`, moves as
before.

## 1. Start: record the scope

1. Run `drainScope` over `npm run queue -- --json` (`node -e` or the
   library), with the ids the message names, if any. The result is exactly the
   accepted, unmerged intents (or the named subset), minus those another person holds.
2. For each id, when its run starts or resumes (as `/auto` step 1: on `main`
   before the branch exists, on the branch after), write
   `auto_authorized: <stamp> by-agent <who>    # <who>: "<the message as written>"`
   (the current UTC time to the minute, `YYYY-MM-DDTHH:MMZ`, and `npm run whoami`'s
   person, as `/auto` step 1 writes it)
   and commit it (`§<id>: auto run started` or `auto run resumed`). The
   same comment goes on the `plan_approved` that `/auto` step 3 writes.
3. Report every id the drain covers. An intent not in the list is not covered.

## 2. A pass

1. Read `npm run queue -- --json` and `npm run sessions -- --json`.
2. `canMove` for each covered intent (accepted, unmerged, no open blocker, no
   stop that needs an answer, no session you did not start holding its
   worktree), with `options.heldBy` (the ids whose worktree a session you did
   not start holds, from `npm run sessions -- --json`), `options.dryRun`
   (`{ [id]: main's tip at that intent's dry run }`) and `options.mainTip`
   (`git rev-parse main`) so a ready
   intent moves once per drain and again after `main` moves. `nextLaunches(movable, { openRuns, heavyRunning, blockers })`
   says which start now: at most three open runs (counting sessions you did not
   start), blockers before the intents they block, then by id. The fourth waits
   for the next pass; that is not a stop.
3. For each launch, run `/auto`'s next step for that intent (its resume table
   decides which). Launch implementers, reviewers, KonMari and live checkers
   as background agents.
4. **Heavy steps one at a time**, across all runs and agents: `npm run verify`
   and mutant re-checks, an end-to-end suite, a live check, a trace or build a plan
   names. Each agent's brief names the heavy step it may run, and the next
   heavy step starts only after that agent reports. Keep the `/auto` step 10
   safety rules in every brief, unchanged.
5. **Never poll, and set no timer.** A background agent's completion starts
   the next step of that run. Keep only each agent's report in your context;
   each run's state is its `metadata.yml` (`auto_round`, `auto_stopped`).

## 3. Stops, answers, and what a merge does

- A stop that needs no answer is resumed by the drain itself: no run yet or a
  closed session, `blocked by <n>` once every blocker is merged, `spec drafted`
  once `spec_accepted` is recorded, `live check owed` once `live_checked` is,
  and `ready for /deliver` for its dry run, **once per drain** (note `main`'s
  tip at that dry run) and again only after `main` moves. Otherwise a ready
  intent does not move: it stays in the inbox as a delivery (`/deliver <id>`),
  so the loop can end. A recorded gate drops its stop from the inbox.
  Every other stop stays in the inbox until a maintainer answers: each
  `NEEDS_ANSWER` reason, `spec drafted` and `live check owed` while their gate
  is missing, `blocked_by record broken` (say "fix `blocked_by` in §<id>'s
  metadata.yml, then `/drain`"), `escalate, owner reads the diff`, `out of rounds`, and a
  red or an error until a maintainer says the cause is cleared.
- **One message may answer several stops**, if it names each gate or delivery
  as today: "spec accepted 114, live check approved 108, /deliver 109". Record
  each gate named, under its own rule (`by-agent`, the words quoted), run each
  `/deliver` as the `/deliver` skill runs it, one at a time, then start the
  next pass. Words that name no id authorise nothing.
- After a merge a maintainer asked for, the next pass starts every intent the
  merge unblocked. An open branch now behind `main` shows in the inbox as
  `rebase <id>`, for a maintainer to ask for: the drain never rebases. A branch
  with no commits beyond `main`'s old tip (a fresh spawn) is re-spawned from the
  new `main` instead, which changes no work.

## 4. The loop ends

It ends when no intent can move (a ready intent dry-run at `main`'s current
tip does not count as one) and none of its agents is running, when a
maintainer interrupts, or after a red it cannot trace (`red verify` or `red
check:intent` that `/auto` would stop on): that run stops with its reason (step
9 of `/auto`), nothing new starts, and the drain ends once the running agents
have finished. Its last output is `npm run inbox`: every intent waiting on a
maintainer, the stop, and the words that move it. `npm run sessions` shows the same
list under "Waiting on you".

**No ledger file.** The drain writes nothing of its own: a new coordinator
session resumes with `/drain`, from each `metadata.yml`.
