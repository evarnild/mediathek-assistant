// The drain's decisions, pure: which intents a maintainer's
// `/drain` covers, which of them can move now, and which runs start in this
// pass. The loop itself is .claude/skills/drain/SKILL.md; this only decides.
// Entries are the rows of `npm run queue -- --json` (queue-lib's queueData):
// `{ id, status, gates, auto, merged, blocked_by, blocked_by_open, ... }`.
import { holderVerdict } from './holder-lib.mjs';
import { isBrokenRecord, parseAutoColumn, stopKind } from './stops-lib.mjs';

/** At most this many open runs, counting runs the drain did not start. */
export const RUN_LIMIT = 3;

/** An id as a lookup key: `'07'`, `7` and `'7'` are one intent. */
export const idKey = (id) => String(Number(id));

/** `gates` reads `I·S·P`, with `-` for a gate not recorded: the first letter is `intent_accepted`. */
const isAccepted = (entry) => entry.status !== 'draft' && String(entry.gates ?? '').startsWith('I');
const isMerged = (entry) => entry.status === 'done' || Boolean(entry.merged);
const isStopped = (entry) => entry.status === 'abandoned' || entry.status === 'deferred';

/**
 * Is the intent inside what a `/drain` message covers: accepted, not
 * merged, and among the named ids when the message names any. Interpretation:
 * an abandoned or deferred intent is not open work, so it is not covered.
 */
export function inScope(entry, namedIds = []) {
  if (!isAccepted(entry) || isMerged(entry) || isStopped(entry)) return false;
  return namedIds.length === 0 || namedIds.map(idKey).includes(idKey(entry.id));
}

/**
 * Does another person hold the intent? `me` is this clone's
 * `<handle>@<computer>` (`npm run whoami`); without it nothing is judged held,
 * as before. An unheld intent, or one held by `me`, is not held by another.
 */
export const heldByOther = (entry, me) => Boolean(me) && holderVerdict({ id: entry.id, holder: entry.holder, me }).state === 'other';

/**
 * The ids to record `auto_authorized` for, ascending: the scope at the time
 * of the message, minus the intents another person holds when `me` is given.
 */
export function drainScope(entries, namedIds = [], me = null) {
  return entries
    .filter((e) => inScope(e, namedIds) && !heldByOther(e, me))
    .map((e) => Number(e.id))
    .sort((a, b) => a - b);
}

/** The spec gate letter of `gates` (`I·S·P`, second place) is set. */
const specAccepted = (entry) => String(entry.gates ?? '').split('·')[1] === 'S';

/**
 * Does a recorded gate clear the stop? `spec drafted` once `spec_accepted`
 * is recorded, `live check owed` once `live_checked` is. The inbox drops the same.
 */
export function gateClearsStop(entry, kind) {
  return (kind === 'spec-gate' && specAccepted(entry)) || (kind === 'live-check' && Boolean(entry.live_checked));
}

/**
 * Can the drain start or resume `/auto` for this intent now? All of:
 * in scope; no open blocker; its stop is none, `blocked by <n>` (clear, as no
 * blocker is open), a stop whose gate is now recorded, or `ready for /deliver`
 * (the dry run, once per drain and again after `main` moves, F3); and no
 * session the drain did not start holds its worktree (`heldBy`: ids).
 * An intent another person holds (`holder:` is not `me`) never moves.
 * `dryRun`: `{ [id]: main's tip at that intent's dry run this drain }` and
 * `mainTip`: main's tip now. `blocked_by record broken` never moves.
 */
export function canMove(entry, { heldBy = [], namedIds = [], dryRun = {}, mainTip = null, me = null } = {}) {
  if (!inScope(entry, namedIds) || heldByOther(entry, me)) return false;
  if ((entry.blocked_by_open ?? []).length !== 0) return false;
  const stop = parseAutoColumn(entry.auto).stopped;
  const kind = stopKind(stop);
  if (isBrokenRecord(stop)) return false;
  if (kind === 'ready') {
    const at = dryRun[idKey(entry.id)];
    if (at !== undefined && at === mainTip) return false;
  } else if (kind !== 'none' && kind !== 'blocker' && !gateClearsStop(entry, kind)) return false;
  return !heldBy.map(idKey).includes(idKey(entry.id));
}

/** The ids that some other open intent lists in `blocked_by` (they start first). */
export function blockerIds(entries) {
  const out = new Set();
  for (const e of entries) {
    if (isMerged(e) || isStopped(e)) continue;
    for (const b of e.blocked_by ?? []) out.add(idKey(b.id));
  }
  return out;
}

/**
 * Which of the movable entries start now: never past `limit` open runs,
 * blockers first (`blockers`, from blockerIds), then by id.
 * `heavyAllowed` is false while a heavy step runs: the pass may start the
 * run, but not a heavy step of it.
 * @returns {{ launches: object[], heavyAllowed: boolean }}
 */
export function nextLaunches(movable, { openRuns = 0, heavyRunning = false, limit = RUN_LIMIT, blockers = new Set() } = {}) {
  const slots = Math.max(0, limit - openRuns);
  const rank = (e) => (blockers.has(idKey(e.id)) ? 0 : 1);
  const ordered = [...movable].sort((a, b) => rank(a) - rank(b) || Number(a.id) - Number(b.id));
  return { launches: ordered.slice(0, slots), heavyAllowed: !heavyRunning };
}
