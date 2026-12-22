---
name: deliver
description: Merge a reviewed mediathek-assistant intent into main, do the bookkeeping, push, and remove its worktree and branch, stopping at the first step that fails. Use only when a maintainer asks to ship or merge a named intent, or asks whether it can ship. Invoke as /deliver <id>.
metadata:
  owner: eric.varnild
  version: 0.5.0
  scope: repository
  status: experimental
  review-tier: reviewed
  ported-from: heraklios/ship@0.1.0
---

# /deliver — merge a reviewed intent and clean up

You are the **coordinator** (the main checkout, on `main`). This skill wraps
`npm run deliver`, which does the steps as tested code. The rules it applies are
`REVIEW-POLICY.md` → "Merging" (preconditions, `--no-ff`, `verify`,
bookkeeping); read that section rather than relying on this file. The
queue is generated, so the bookkeeping commit holds `metadata.yml` only.

## The request

`/deliver <id>` is a maintainer's explicit request, for intent §id only and in this
conversation, to record the live check (below), merge, push, and remove the
worktree and branch. Run nothing without that request, and never for an id
the maintainer didn't name. If no id was given, ask for it; don't guess one from
`npm run queue` or the sessions list. A request for one id doesn't carry over to
another.

## Run it

1. **The live check.** Add `--live-checked "<the maintainer's words>"` only when
   the maintainer's message invoking `/deliver` says they approve the live-check
   result, or ran the check themselves (for example "live check approved,
   /deliver 4"), quoting their words as they wrote them. It means "I read
   the live-check result, did the owner-only steps, and approve it". If another
   person holds the intent, say so and get a confirming yes before recording
   (`intents/README.md` → "Any maintainer, any gate"). Never
   add it from your own reading of the state, from `review.md`, or from an
   agent's browser run, including the live checker's: that is the evidence,
   not the approval. Without it, a live check that is owed and not
   recorded stops the run, which is the right outcome.
2. **Who.** The run records who asked: `delivered: <stamp>` on `main` and the
   bookkeeping commit's subject name the person `npm run whoami` prints, and a
   `--live-checked` gate carries the same person as `by-agent`. If `whoami`
   fails, the run stops at `start` and writes nothing; tell the maintainer its
   message (they set `git config mediathek-assistant.computer <label>` once per clone).
3. **Attribution.** Pass each attribution line your session was given for
   commits as `--trailer "<line>"` (repeat the flag). The script adds none of
   its own.
4. **Run:** `npm run deliver -- <id> [--live-checked "…"] [--trailer "…"]…`
5. **`/deliver <id> --dry-run`, or "can §N ship?"** or any question about
   readiness: run `npm run deliver -- <id> --dry-run` instead. It changes
   nothing (it does not even fetch) and prints every step as done, to do, or
   the first thing that would stop it.
6. **Where:** the script runs only from the main checkout, on `main`. From
   a worktree it stops at `start` with "run from the main checkout"; relay
   that, don't work around it.

## Relay the report

Delivery also deletes the intent's remote branch `origin/<b>` once its tip is in `main`: the report says `deleted origin/<b>`, `skipped`, or `LEFT` with the exact command. Give the maintainer the script's report as it is: one line per step (commit
hashes, the push range, removed paths), or the step it stopped at and why.
Then:

- **Stopped:** say which step and what the script advises. Don't work around
  it: no `--force`, no reset, no `branch -D`, no hand-editing to get past a
  check, and don't commit another session's uncommitted intent folder as your
  own. A red `verify` after the merge is reported, not undone; whether to
  revert is the maintainer's call.
- **"Left for you":** the worktree folder is held open by a session or an
  editor. Tell the maintainer to close it, then run
  `npm run deliver -- <id> --cleanup`. Don't stop processes.
  The same step deletes the intent's `../mediathek-assistant-wt/live-checks/<id>-r<n>` and
  `<id>-r<n>-coord` evidence folders; one it cannot delete shows as "delete … by hand", for
  the maintainer to remove.
- **Re-running** `/deliver <id>` after fixing what stopped a run resumes where
  it stopped; only on the maintainer's request.
- **Complete:** say so.
