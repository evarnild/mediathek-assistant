// The git half of holding an intent: read the holder from main,
// and write `holder:` with one commit on main that touches that file alone.
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseMetadata } from './intent-check-lib.mjs';
import { heldBy, setHolder } from './holder-lib.mjs';
import { git } from './session-io.mjs';

/** `{dir, text}` of intent `id`'s metadata.yml as committed on main, or null when main has no folder for it. */
export function mainIntent(root, id) {
  try {
    const dirs = git(root, 'ls-tree', '--name-only', 'main:intents').split(/\r?\n/);
    const name = dirs.find((d) => d.startsWith(`${id}-`));
    if (!name) return null;
    return { dir: `intents/${name}`, text: git(root, 'show', `main:intents/${name}/metadata.yml`) };
  } catch {
    return null;
  }
}

/** The holder recorded on main: a string, or null when empty. */
export function mainHolder(intent) {
  return heldBy(parseMetadata(intent.text).holder);
}

/**
 * Writes `holder: <who>` and commits it on main (`\u00a7<id>: held by <who>`),
 * that file only. Returns `{ok:true, hash}` or `{ok:false, why}` without
 * touching anything when the main checkout is not on main or the file is dirty.
 * It never pushes.
 */
export function commitHolder(root, id, intent, who, trailers = []) {
  const current = git(root, 'rev-parse', '--abbrev-ref', 'HEAD');
  if (current !== 'main') return { ok: false, why: `the main checkout is on "${current}", not main` };
  const rel = `${intent.dir}/metadata.yml`;
  if (git(root, 'status', '--porcelain', '--', rel)) return { ok: false, why: `${rel} has uncommitted changes on main` };
  const file = join(root, rel);
  writeFileSync(file, setHolder(readFileSync(file, 'utf8'), who));
  const lines = [`\u00a7${id}: held by ${who}`, ...(trailers.length ? ['', ...trailers] : [])];
  try {
    git(root, 'add', '--', rel);
    git(root, 'commit', '-q', '-m', lines.join('\n'), '--', rel);
  } catch (e) {
    writeFileSync(file, intent.text);
    try {
      git(root, 'restore', '--staged', '--', rel);
    } catch {
      // nothing staged to undo
    }
    return { ok: false, why: `the commit failed: ${String(e.stderr ?? e.message).trim()}` };
  }
  return { ok: true, hash: git(root, 'rev-parse', '--short', 'HEAD') };
}
