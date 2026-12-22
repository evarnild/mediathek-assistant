// The git/fs half of the queue, shared by queue.mjs, inbox.mjs and
// sessions.mjs: the entries read from main's and the branches' metadata.yml.
// `queueIo(root)` binds it to a checkout. The pure half is queue-lib.mjs.
import { existsSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { isMerged } from './blockers-lib.mjs';
import { parseMetadata } from './intent-check-lib.mjs';
import { pickSource } from './queue-lib.mjs';
import { git } from './session-io.mjs';
import { describeBranch, holderFor, intentRefs, mainIsBehindOrigin } from './branch-copy-io.mjs';
import { divergedProblem, whereOf } from './branch-copy-lib.mjs';
import { whoami } from './maintainers-io.mjs';

const MAIN = 'main';

/** What the speaking branch copy adds to an entry: its origin counts, staleness and any Problems line. */
function branchFacts(id, found) {
  return { remote: found.remote, staleDays: found.staleDays, problems: found.pick.note === 'diverged' ? [divergedProblem(id, found.branch)] : [] };
}

export function queueIo(root) {
  /** `git`, or null when it fails (a missing path in a tree, say). */
  function tryGit(...a) {
    try {
      return git(root, ...a);
    } catch {
      return null;
    }
  }

  /** Intent folder names (`47-slug`) in `ref`'s intents/ directory. */
  function intentDirs(ref) {
    const out = tryGit('ls-tree', '--name-only', `${ref}:intents`);
    return (out ?? '').split(/\r?\n/).filter((d) => /^\d+-/.test(d));
  }

  /** Position of the merge commit `hash` on main's first-parent history, 0 = newest; null if not found. */
  function mergeRankFinder() {
    const log = (tryGit('log', '--first-parent', '--format=%H', MAIN) ?? '').split(/\r?\n/).filter(Boolean);
    return (hash) => {
      if (!hash || hash.length < 7) return null;
      const i = log.findIndex((h) => h.startsWith(hash));
      return i < 0 ? null : i;
    };
  }

  /**
   * One entry per intent main has a folder for, plus every intent that only
   * origin has (another computer pushed it). The speaking copy of
   * the branch is the local one, or origin's when that is ahead; the
   * holder is what this computer sees.
   */
  function collectEntries() {
    const rankOf = mergeRankFinder();
    const refs = intentRefs(root);
    const who = whoami(root);
    const me = who.ok ? who.who : null;
    const dirs = intentDirs(MAIN);
    const mainBehindOrigin = mainIsBehindOrigin(root);
    const ids = new Set(dirs.map((d) => d.slice(0, d.indexOf('-'))));
    for (const [id, e] of refs) if (e.remote) ids.add(id);
    const entries = [];
    for (const id of [...ids].sort((x, y) => Number(x) - Number(y))) {
      const entry = readEntry(id, { refs, me, rankOf, dirs, mainBehindOrigin });
      if (entry) entries.push(entry);
    }
    return entries;
  }

  function readEntry(id, { refs, me, rankOf, dirs, mainBehindOrigin }) {
    const dir = dirs.find((d) => d.startsWith(`${id}-`));
    const text = dir ? tryGit('show', `${MAIN}:intents/${dir}/metadata.yml`) : null;
    const mainMeta = text === null ? null : parseMetadata(text);
    const ctx = { mainMetadata: mainMeta, mainBehindOrigin };
    const seen = describeBranch(root, id, refs.get(id), { me, ...ctx });
    const conflict = seen?.conflict === true; // two branch names carry this id: say so, and show what main holds
    const found = seen && !conflict && seen.metadata ? seen : null;
    const merged = found ? tryGit('merge-base', '--is-ancestor', found.ref, MAIN) !== null : false;
    const picked = pickSource(mainMeta, found?.metadata ?? null, merged);
    if (!picked) return null;
    if (conflict) picked.source = 'branch conflict';
    else if (picked.source === 'branch' && found.pick.ref === 'remote') picked.source = 'origin';
    const speaks = picked.source === 'branch' || picked.source === 'origin';
    const holder = speaks ? found.holder : holderFor(root, id, null, ctx);
    return {
      id,
      ...picked,
      ...(speaks ? branchFacts(id, found) : { remote: null, staleDays: null, problems: [] }),
      holder,
      where: whereOf(holder, me),
      mainMerged: isMerged(mainMeta),
      mergeRank: picked.metadata.status === 'done' ? rankOf(picked.metadata.merged) : null,
    };
  }

  function allIntentIds() {
    const refs = (tryGit('for-each-ref', '--format=%(refname:short)', 'refs/heads') ?? '').split(/\r?\n/).filter(Boolean);
    const ids = new Set();
    for (const ref of new Set([MAIN, ...refs])) {
      for (const dir of intentDirs(ref)) ids.add(dir.slice(0, dir.indexOf('-')));
    }
    const onDisk = join(root, 'intents');
    if (existsSync(onDisk)) {
      for (const dir of readdirSync(onDisk)) if (/^[0-9]+-/.test(dir)) ids.add(dir.slice(0, dir.indexOf('-')));
    }
    return [...ids];
  }

  return { tryGit, collectEntries, allIntentIds };
}
