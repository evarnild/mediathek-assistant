// Commits one file's new text onto a branch, whether or not a
// worktree here has it checked out. In the worktree: an ordinary commit of
// that file alone. Without one: a temporary index, `commit-tree` and
// `update-ref` with the old value, so a branch moved meanwhile is never
// overwritten and no checkout is disturbed.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { git } from './session-io.mjs';
import { worktreeOf } from './branch-copy-io.mjs';

/**
 * @returns {{ok:true, hash:string}|{ok:false, why:string}}
 */
export function commitFileOnBranch(root, branch, rel, text, message) {
  const wt = worktreeOf(root, branch);
  return wt ? commitInWorktree(wt, rel, text, message) : commitWithoutWorktree(root, branch, rel, text, message);
}

function commitInWorktree(wt, rel, text, message) {
  if (git(wt, 'status', '--porcelain', '--', rel)) return { ok: false, why: `${rel} has uncommitted changes in ${wt}` };
  const file = join(wt, rel);
  const before = readFileSync(file, 'utf8');
  writeFileSync(file, text);
  try {
    git(wt, 'add', '--', rel);
    git(wt, 'commit', '-q', '-m', message, '--', rel);
  } catch (e) {
    writeFileSync(file, before);
    git(wt, 'reset', '-q', '--', rel);
    return { ok: false, why: `the commit failed: ${String(e.stderr ?? e.message).trim()}` };
  }
  return { ok: true, hash: git(wt, 'rev-parse', '--short', 'HEAD') };
}

function commitWithoutWorktree(root, branch, rel, text, message) {
  const old = git(root, 'rev-parse', `refs/heads/${branch}`);
  const mode = git(root, 'ls-tree', branch, '--', rel).split(/\s+/)[0] || '100644';
  const dir = mkdtempSync(join(tmpdir(), 'h112-idx-'));
  const env = { ...process.env, GIT_INDEX_FILE: join(dir, 'index') };
  const run = (input, ...args) => execFileSync('git', args, { cwd: root, env, input, encoding: 'utf8', stdio: ['pipe', 'pipe', 'pipe'] }).trim();
  try {
    run(undefined, 'read-tree', old);
    const blob = run(text, 'hash-object', '-w', '--stdin');
    run(undefined, 'update-index', '--cacheinfo', `${mode},${blob},${rel}`);
    const tree = run(undefined, 'write-tree');
    const commit = run(undefined, 'commit-tree', tree, '-p', old, '-m', message);
    git(root, 'update-ref', `refs/heads/${branch}`, commit, old);
    return { ok: true, hash: commit.slice(0, 7) };
  } catch (e) {
    return { ok: false, why: `the commit failed: ${String(e.stderr ?? e.message).trim()}` };
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}
