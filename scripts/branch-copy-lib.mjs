// Which copy of an intent branch speaks, and what the two computers see of it.
// Pure: no git, no fs. The git half is
// branch-copy-io.mjs; queue, sessions, spawn, hold, push-branch and
// inbox all use these functions, so the rule has one home.
import { TERMINAL_STATUSES } from './queue-lib.mjs';

/** A branch is stale after this many days without a pushed commit. */
export const STALE_DAYS = 7;
/** `git fetch` is capped at this many ms. */
export const FETCH_TIMEOUT_MS = 15_000;
/** The fetch, as `fetchOrigin` runs it. */
export const FETCH_ARGS = ['fetch', '--prune', '--quiet', 'origin'];

const DAY = 86_400;

/**
 * B8. `local` / `remote` are the tips (or null); `ahead` is the commits the
 * local branch has that origin lacks, `behind` the commits origin has that it
 * lacks. Returns the copy that speaks (`'local'` or `'remote'`, null when
 * neither exists), `remote` as `{ahead, behind}` (null when origin has no such
 * branch) and a `note`.
 *
 * @returns {{ref:'local'|'remote'|null, remote:{ahead:number,behind:number}|null, note:string|null}}
 */
export function pickCopy({ local, remote, ahead = 0, behind = 0 }) {
  if (!local && !remote) return { ref: null, remote: null, note: null };
  if (!remote) return { ref: 'local', remote: null, note: null };
  if (!local) return { ref: 'remote', remote: { ahead: 0, behind: 0 }, note: null };
  const counts = { ahead, behind };
  if (ahead > 0 && behind > 0) return { ref: 'remote', remote: counts, note: 'diverged' };
  if (ahead > 0) return { ref: 'local', remote: counts, note: `unpushed ${ahead}` };
  if (behind > 0) return { ref: 'remote', remote: counts, note: `behind origin ${behind}` };
  return { ref: 'local', remote: counts, note: null };
}

/**
 * B9. The holder an intent has on this computer: the speaking copy's, else
 * main's, or origin/main's where local main is behind it. Null when empty.
 */
export function holderHere({ copyHolder = null, mainHolder = null, originMainHolder = null, mainBehindOrigin = false }) {
  if (copyHolder) return copyHolder;
  return (mainBehindOrigin ? originMainHolder || mainHolder : mainHolder) || null;
}

/** 'here' (the holder is me), 'elsewhere' (another person), null (nobody, or I am unknown). */
export function whereOf(holder, me) {
  if (!holder || !me) return null;
  return holder === me ? 'here' : 'elsewhere';
}

/** B11. Whole days (rounded up) when the branch is stale, else null. */
export function staleDays({ where, status, tipUnix, nowUnix }) {
  if (where !== 'elsewhere' || TERMINAL_STATUSES.includes(status) || !Number.isFinite(tipUnix)) return null;
  const age = nowUnix - tipUnix;
  return age > STALE_DAYS * DAY ? Math.ceil(age / DAY) : null;
}

/** `3d`, `5h` or `12m`: an age in seconds, for "pushed <age> ago". */
export function ageText(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  if (s >= DAY) return `${Math.floor(s / DAY)}d`;
  if (s >= 3600) return `${Math.floor(s / 3600)}h`;
  return `${Math.floor(s / 60)}m`;
}

/** The Problems line for a diverged branch. */
export const divergedProblem = (id, b) => `\u00a7${id}: ${b} and origin/${b} have diverged; nothing is forced, decide which to keep`;

/** The `pushed` column of sessions: `=`, `↑n`, `↓n`, `diverged` or `none`. */
export function pushedColumn(remote) {
  if (!remote) return 'none';
  if (remote.ahead > 0 && remote.behind > 0) return 'diverged';
  if (remote.ahead > 0) return `\u2191${remote.ahead}`;
  if (remote.behind > 0) return `\u2193${remote.behind}`;
  return '=';
}

/** The queue line's holder, where and note words, as an array of parts. */
export function holderParts({ holder, where, remote, staleDays: stale }) {
  const parts = [holder ? `held ${holder}` : 'held by nobody'];
  if (where) parts.push(where);
  if (remote?.ahead && !remote.behind) parts.push(`unpushed ${remote.ahead}`);
  if (remote?.behind && !remote.ahead) parts.push(`behind origin ${remote.behind}`);
  if (remote?.ahead && remote?.behind) parts.push('diverged');
  if (stale) parts.push(`stale ${stale}d`);
  return parts;
}

/** The one line when origin cannot be reached. `lastFetch` is `YYYY-MM-DDTHH:MMZ` or null. */
export const notReachedLine = (why, lastFetch) =>
  `origin not reached (${why}); remote branches as last fetched ${lastFetch ?? 'never'}`;

/** `YYYY-MM-DDTHH:MMZ` from epoch milliseconds. */
export const stamp = (ms) => new Date(ms).toISOString().replace(/:\d{2}\.\d{3}Z$/, 'Z');
