// The git half of reading the other computer: the capped,
// prompt-free fetch, the intent branches on both sides, which copy speaks, and
// bringing a local branch to origin's. The rules are in branch-copy-lib.mjs.
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseBranch, parseMetadata } from './intent-check-lib.mjs';
import { heldBy, holderVerdict } from './holder-lib.mjs';
import { git } from './session-io.mjs';
import { ageText, FETCH_ARGS, FETCH_TIMEOUT_MS, holderHere, notReachedLine, pickCopy, stamp, staleDays, whereOf } from './branch-copy-lib.mjs';
import { PROMPT_FREE_ENV } from './push-branch-lib.mjs';
import { TERMINAL_STATUSES } from './queue-lib.mjs';
import { elsewhereRow, parseWorktreeList } from './session-lib.mjs';

/** `git`, or null when it fails. */
export function tryGit(cwd, ...args) {
  try {
    return git(cwd, ...args);
  } catch {
    return null;
  }
}

/** Whether this clone has a remote named origin. */
export const hasOrigin = (root) => (tryGit(root, 'remote') ?? '').split(/\r?\n/).includes('origin');

// F13: FETCH_HEAD's mtime is not the last successful fetch's time (a
// failed or killed fetch truncates it and sets it to now), so a fetch that succeeds writes
// its time to this file of the clone's own, in the git common dir and never committed.
const LAST_FETCH_FILE = 'mediathek-assistant-last-fetch';

function lastFetchPath(root) {
  const common = tryGit(root, 'rev-parse', '--path-format=absolute', '--git-common-dir');
  return common ? join(resolve(root, common), LAST_FETCH_FILE) : null;
}

/** When `git fetch` last succeeded here (the time `fetchOrigin` recorded), as `YYYY-MM-DDTHH:MMZ`, or null. */
export function lastFetch(root) {
  const file = lastFetchPath(root);
  if (!file) return null;
  try {
    const ms = Date.parse(readFileSync(file, 'utf8').trim());
    return Number.isNaN(ms) ? null : stamp(ms);
  } catch {
    return null;
  }
}

/** Records a successful fetch's time; a clone that cannot be written to just has no time. */
function recordFetch(root) {
  const file = lastFetchPath(root);
  if (!file) return;
  try {
    writeFileSync(file, `${new Date().toISOString()}\n`);
  } catch {
    // no time recorded: lastFetch says "never"
  }
}

/**
 * `git fetch --prune --quiet origin`, capped at 15 s, never prompting.
 * `{ skipped: true }` with `--no-fetch` or no origin; `{ ok: true }`; or
 * `{ ok: false, line }` with the one line (the caller prints it to stderr).
 */
export function fetchOrigin(root, { noFetch = false } = {}) {
  if (noFetch || !hasOrigin(root)) return { ok: true, skipped: true, line: null };
  const r = spawnSync('git', FETCH_ARGS, {
    cwd: root,
    encoding: 'utf8',
    env: { ...process.env, ...PROMPT_FREE_ENV },
    timeout: FETCH_TIMEOUT_MS,
  });
  if (!r.error && r.status === 0) {
    recordFetch(root);
    return { ok: true, skipped: false, line: null };
  }
  const why = r.error ? (r.error.code === 'ETIMEDOUT' ? 'timed out' : r.error.message) : (r.stderr.trim().split(/\r?\n/).pop() || `exit ${r.status}`);
  return { ok: false, skipped: false, line: notReachedLine(why, lastFetch(root)) };
}

/**
 * Every intent branch, local and on origin, from one `for-each-ref`:
 * `Map<id, { local: {name, sha, unix}|null, remote: {...}|null, names: string[] }>`.
 * `names` has more than one entry when two branch names carry one id.
 */
export function intentRefs(root) {
  const out = tryGit(root, 'for-each-ref', '--format=%(refname)%09%(objectname)%09%(committerdate:unix)', 'refs/heads', 'refs/remotes/origin') ?? '';
  const map = new Map();
  for (const line of out.split(/\r?\n/).filter(Boolean)) {
    const [ref, sha, unix] = line.split('\t');
    const isRemote = ref.startsWith('refs/remotes/origin/');
    const name = ref.slice(isRemote ? 'refs/remotes/origin/'.length : 'refs/heads/'.length);
    const id = parseBranch(name)?.id;
    if (!id) continue;
    const e = map.get(id) ?? { local: null, remote: null, names: [] };
    e[isRemote ? 'remote' : 'local'] = { name, sha, unix: Number(unix) };
    if (!e.names.includes(name)) e.names.push(name);
    map.set(id, e);
  }
  return map;
}

/** `{ahead, behind}` of `a` against `b` (commits only a has, commits only b has). */
export function counts(root, a, b) {
  const [ahead, behind] = (tryGit(root, 'rev-list', '--left-right', '--count', `${a}...${b}`) ?? '0\t0').split(/\s+/).map(Number);
  return { ahead, behind };
}

/** `{dir, metadata, text}` of intent `id` as `ref` has it, or null. */
export function metadataAt(root, ref, id) {
  const dirs = tryGit(root, 'ls-tree', '--name-only', `${ref}:intents`);
  const name = (dirs ?? '').split(/\r?\n/).find((d) => d.startsWith(`${id}-`));
  if (!name) return null;
  const text = tryGit(root, 'show', `${ref}:intents/${name}/metadata.yml`);
  return text === null ? null : { dir: `intents/${name}`, metadata: parseMetadata(text), text };
}

/** Whether local main is strictly behind origin/main (the holder check then also reads origin/main's holder). */
export function mainIsBehindOrigin(root) {
  const main = tryGit(root, 'rev-parse', '--verify', '--quiet', 'refs/heads/main');
  const origin = tryGit(root, 'rev-parse', '--verify', '--quiet', 'refs/remotes/origin/main');
  return Boolean(main && origin && main !== origin && tryGit(root, 'merge-base', '--is-ancestor', 'main', 'origin/main') !== null);
}

/**
 * This computer's view of the holder, given the speaking copy's metadata.
 * `ctx` lets a caller that loops over many intents pass what it already has:
 * `mainMetadata` (main's parsed metadata, or null) and `mainBehindOrigin`.
 */
export function holderFor(root, id, copyMetadata, ctx = {}) {
  const copyHolder = heldBy(copyMetadata?.holder);
  if (copyHolder) return copyHolder;
  const main = ctx.mainMetadata !== undefined ? ctx.mainMetadata : metadataAt(root, 'main', id)?.metadata;
  const behind = ctx.mainBehindOrigin ?? mainIsBehindOrigin(root);
  const originMain = behind ? metadataAt(root, 'origin/main', id)?.metadata : null;
  return holderHere({ copyHolder: null, mainHolder: heldBy(main?.holder), originMainHolder: heldBy(originMain?.holder), mainBehindOrigin: behind });
}

/**
 * Everything the readers need about one intent's branch: the copy that speaks,
 * its metadata, the holder here, where, the remote counts and
 * staleness. `me` is this clone's person (or null), `nowUnix` the clock.
 */
export function describeBranch(root, id, entry, { me = null, nowUnix = Math.floor(Date.now() / 1000), ...ctx } = {}) {
  if (!entry || (!entry.local && !entry.remote)) return null;
  if (entry.names.length > 1) return { conflict: true, names: entry.names };
  const { local, remote } = entry;
  const pick = pickOf(root, local, remote);
  const branch = (local ?? remote).name;
  const ref = pick.ref === 'remote' ? `origin/${branch}` : branch;
  const found = metadataAt(root, ref, id);
  const holder = holderFor(root, id, found?.metadata, ctx);
  const where = whereOf(holder, me);
  return {
    conflict: false,
    branch,
    ref,
    pick,
    dir: found?.dir ?? null,
    metadata: found?.metadata ?? null,
    holder,
    where,
    remote: pick.remote,
    remoteTipUnix: remote?.unix ?? null,
    staleDays: staleOf(remote, where, found, nowUnix),
  };
}

function pickOf(root, local, remote) {
  const differ = local && remote && local.sha !== remote.sha;
  const n = differ ? counts(root, local.name, `origin/${remote.name}`) : {};
  return pickCopy({ local: local?.sha ?? null, remote: remote?.sha ?? null, ...n });
}

function staleOf(remote, where, found, nowUnix) {
  return remote ? staleDays({ where, status: found?.metadata?.status, tipUnix: remote.unix, nowUnix }) : null;
}

/** The worktree path that has branch `b` checked out, or null. */
export function worktreeOf(root, b) {
  return parseWorktreeList(tryGit(root, 'worktree', 'list', '--porcelain') ?? '').find((w) => w.branch === b)?.path ?? null;
}

/**
 * Brings local branch `b` to `origin/<b>` without rewriting
 * anything. Returns `{ state }` with state one of `none` (origin has no such
 * branch), `same`, `created`, `fast-forwarded`, `local ahead`, `diverged`, or
 * `dirty` (a worktree holds it with uncommitted changes; nothing moved).
 * A branch a worktree has checked out is fast-forwarded inside that worktree,
 * never by update-ref (which would desync its index).
 */
export function bringToOrigin(root, b) {
  const remote = tryGit(root, 'rev-parse', '--verify', '--quiet', `refs/remotes/origin/${b}`);
  if (!remote) return { state: 'none' };
  const local = tryGit(root, 'rev-parse', '--verify', '--quiet', `refs/heads/${b}`);
  if (!local) {
    git(root, 'branch', '--track', b, `origin/${b}`);
    return { state: 'created' };
  }
  if (local === remote) return { state: 'same' };
  const { ahead, behind } = counts(root, b, `origin/${b}`);
  if (ahead > 0 && behind > 0) return { state: 'diverged' };
  if (behind === 0) return { state: 'local ahead' };
  const wt = worktreeOf(root, b);
  if (wt) {
    if (tryGit(wt, 'status', '--porcelain')) return { state: 'dirty', path: wt };
    git(wt, 'merge', '--ff-only', '-q', `origin/${b}`);
  } else {
    git(root, 'update-ref', `refs/heads/${b}`, remote, local);
  }
  return { state: 'fast-forwarded' };
}

/**
 * One `elsewhere` row per intent branch on origin whose holder is the
 * other computer, that no worktree here carries and that is not finished or
 * merged. `worktreeIds` are the intent ids that have a worktree here.
 */
export function elsewhereRows(root, refs, { worktreeIds, me, mainBehindOrigin }) {
  const rows = [];
  for (const [id, entry] of refs) {
    if (!entry.remote || worktreeIds.has(id)) continue;
    const d = describeBranch(root, id, entry, { me, mainBehindOrigin });
    if (!d || d.conflict || d.where !== 'elsewhere' || !d.metadata) continue;
    if (TERMINAL_STATUSES.includes(d.metadata.status) || tryGit(root, 'merge-base', '--is-ancestor', `origin/${d.branch}`, 'main') !== null) continue;
    const { ahead, behind } = counts(root, `origin/${d.branch}`, 'main');
    rows.push(elsewhereRow({ id, branch: d.branch, metadata: d.metadata, ahead, behind, holder: d.holder, staleDays: d.staleDays }));
  }
  return rows;
}

/**
 * The holder verdict for intent `id` as this computer sees it,: when
 * origin has the branch, the text says when it was last pushed (the tip's
 * committer date, the nearest thing git keeps to a push time).
 */
export function verdictFor(id, seen, me, nowUnix = Math.floor(Date.now() / 1000)) {
  const pushed = seen && !seen.conflict && seen.remoteTipUnix !== null;
  return holderVerdict({
    id,
    holder: seen && !seen.conflict ? seen.holder : null,
    me,
    branch: pushed ? seen.branch : null,
    pushedAgo: pushed ? ageText(nowUnix - seen.remoteTipUnix) : null,
  });
}

/** `verdictFor` with no branch to describe falling back to main's holder, as spawn and hold read it. */
export function verdictHere(root, id, seen, me) {
  return verdictFor(id, seen ?? { holder: holderFor(root, id, null), remoteTipUnix: null, branch: null }, me);
}

/** Runs `npm run push-branch -- <id>` as a child (spawn and hold push through it): spawnSync's result. */
export function runPushBranch(root, id) {
  return spawnSync(process.execPath, [join(dirname(fileURLToPath(import.meta.url)), 'push-branch.mjs'), id], { cwd: root, encoding: 'utf8' });
}
