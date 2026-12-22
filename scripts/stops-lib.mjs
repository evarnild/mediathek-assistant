// The stop reasons /auto writes into `auto_stopped` (.claude/skills/auto/SKILL.md,
// steps 1 and 9), sorted by who can clear them. One home for the lists, shared by
// the drain (`canMove`) and the inbox, so the two cannot drift. Pure: no fs, no git.

/**
 * Stops whose resume needs the owner's *answer*, which a bare `/auto <id>`
 * cannot carry. The strings are the
 * ones .claude/skills/auto/SKILL.md writes, matched as prefixes (a stop may add detail).
 */
export const NEEDS_ANSWER = [
  'spec questions',
  'decision needed',
  'spec or plan amendment needed',
  'critical finding',
  'plan exists unapproved',
  'plan found the spec incomplete',
];
/** Stops the skill does not resume at all: the intent continues by hand. */
export const BY_HAND = ['out of rounds'];
/** Stops /auto writes at step 4 for an unmerged prerequisite or a broken blocked_by record. */
export const BLOCKER_STOPS = ['blocked by', 'blocked_by record broken'];
/** The stop waiting for the owner's `spec_accepted`. */
export const SPEC_GATE = ['spec drafted'];
/** The stop waiting for the owner's approval of the live-check result. */
export const LIVE_CHECK = ['live check owed'];
/** The stop waiting for the owner to read the diff. */
export const DIFF_READ = ['escalate'];
/** The end state: the dry run is done and `/deliver <id>` is the owner's. */
export const READY = ['ready for /deliver', 'ready for /ship'];
/**
 * Stops the owner clears by saying the cause is gone (/auto step 1's last row):
 * a red, an agent error, a mismatch, a held worktree, too many sessions.
 */
export const RED = [
  'red verify',
  'red check:intent',
  'agent error',
  're-check mismatch',
  'live check mismatch',
  'ship dry-run blocked',
  'branch push rejected',
  'branch push refused',
  'worktree held by another session',
  'too many sessions',
];

export const startsWithAny = (text, list) => list.some((p) => text.startsWith(p));

/**
 * What kind of stop a reason is: `none` (no stop), `needs-answer`, `spec-gate`,
 * `live-check`, `diff-read`, `by-hand`, `blocker`, `ready` or `red`. A reason
 * no list knows is `red` too: the safe reading is that the owner must look,
 * never that it may be resumed unseen.
 */
export function stopKind(autoStopped) {
  const stop = typeof autoStopped === 'string' ? autoStopped.trim() : '';
  if (stop === '') return 'none';
  if (startsWithAny(stop, NEEDS_ANSWER)) return 'needs-answer';
  if (startsWithAny(stop, SPEC_GATE)) return 'spec-gate';
  if (startsWithAny(stop, LIVE_CHECK)) return 'live-check';
  if (startsWithAny(stop, DIFF_READ)) return 'diff-read';
  if (startsWithAny(stop, BY_HAND)) return 'by-hand';
  if (startsWithAny(stop, BLOCKER_STOPS)) return 'blocker';
  if (startsWithAny(stop, READY)) return 'ready';
  return 'red';
}

/** True when some list names the reason (as `stopKind` would not fall back to `red` for it). */
export function isKnownStop(reason) {
  return [NEEDS_ANSWER, SPEC_GATE, LIVE_CHECK, DIFF_READ, BY_HAND, BLOCKER_STOPS, READY, RED].some((l) => startsWithAny(reason, l));
}

/**
 * Reads the queue's `auto` column (`auto · r2 · live check owed`, queue-lib's
 * autoSummary): `{ authorized, round, stopped }`. An empty column is not
 * authorised; `auto` alone is a run with no stop yet.
 */
export function parseAutoColumn(text) {
  const parts = typeof text === 'string' && text !== '' ? text.split(' · ') : [];
  if (parts[0] !== 'auto') return { authorized: false, round: null, stopped: null };
  let rest = parts.slice(1);
  let round = null;
  if (/^r\d+$/.test(rest[0] ?? '')) {
    round = Number(rest[0].slice(1));
    rest = rest.slice(1);
  }
  return { authorized: true, round, stopped: rest.length ? rest.join(' · ') : null };
}

/** The broken-record stop (`blocked_by record broken`): only the owner fixing `blocked_by` clears it. */
export const isBrokenRecord = (stop) => typeof stop === 'string' && stop.trim().startsWith('blocked_by record broken');
