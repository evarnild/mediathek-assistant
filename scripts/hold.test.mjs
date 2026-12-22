// `npm run hold`, `npm run spawn` and a handover through the branch, across two
// clones of a throwaway origin.
import { existsSync } from 'node:fs';
import { afterEach, beforeEach, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { commitIntent, git, gitTry, gitWith, makeTwoClones, run } from './test-support/two-clones.mjs';

let t;
let n = 100;
const originTip = (b) => gitTry(t.origin, 'rev-parse', '--verify', '--quiet', `refs/heads/${b}`);
const wtOf = (clone, id) => `${t.sandbox}/${clone}/mediathek-assistant-wt/${id}-s${id}`;

/** Intent `id` spawned and pushed in clone a (held by a). */
/** Stands in for a push of main (main is pushed by deliver, never here): a's main reaches origin, then b's main. */
function mainReachesB() {
  git(t.a, 'push', '-q', 'origin', 'main');
  git(t.b, 'fetch', '-q', 'origin');
  git(t.b, 'merge', '-q', '--ff-only', 'origin/main');
}

function spawnedInA(id) {
  commitIntent(t.a, id, { status: 'accepted' });
  const r = run(t.a, 'spawn-intent.mjs', [String(id), '--no-install']);
  expect(r.status, r.stderr).toBe(0);
  return r;
}

describe('spawn and the branch on origin', { timeout: 180_000 }, () => {
  let id;
  beforeEach(() => {
    t = makeTwoClones('h112-hold-'); // fresh clones per test: no case leaks into the next
    id = ++n;
  }, 60_000); // a hook runs git several times; the 10 s default timed out under full-suite load
  afterEach(() => t.cleanup(), 60_000);

  it('pushes the branch after creating the worktree, so origin has it', () => {
    const r = spawnedInA(id);
    expect(r.stdout).toContain('pushed (new)');
    expect(originTip(`fix/${id}-s${id}`)).toBe(git(t.a, 'rev-parse', `fix/${id}-s${id}`));
  });

  it('clone b adopts origin\'s branch when it has none, refuses it while a holds it, and creates no worktree', () => {
    spawnedInA(id);
    const r = run(t.b, 'spawn-intent.mjs', [String(id), '--no-install']);
    expect(r.status).toBe(1);
    expect(r.stderr).toMatch(new RegExp(`\u00a7${id} is held by ada@old-laptop \\(origin/fix/${id}-s${id} pushed \\d+[mhd] ago\\)\\. To take it over: npm run hold -- ${id}`));
    expect(existsSync(wtOf('b', id))).toBe(false);
    expect(gitTry(t.b, 'rev-parse', '--verify', '--quiet', `refs/heads/fix/${id}-s${id}`)).toBeNull();
  });

  it('hold in b brings the branch to origin, writes the holder on main and the branch, pushes it; then a is refused and rejected', () => {
    spawnedInA(id);
    const b = `fix/${id}-s${id}`;
    const wt = wtOf('a', id);
    git(wt, 'commit', '-q', '--allow-empty', '-m', 'a work');
    expect(run(t.a, 'push-branch.mjs', [String(id)]).status).toBe(0);
    mainReachesB();
    const h = run(t.b, 'hold.mjs', [String(id)]);
    expect(h.status, h.stderr + h.stdout).toBe(0);
    expect(h.stdout).toContain('last pushed');
    expect(h.stdout).toContain('from ada@old-laptop; work there may be unpushed');
    expect(gitTry(t.b, 'log', '-1', '--format=%s', 'main')).toBe(`\u00a7${id}: held by ada@new-laptop`);
    expect(git(t.b, 'log', '-1', '--format=%s', b)).toBe(`\u00a7${id}: held by ada@new-laptop`);
    expect(git(t.b, 'log', '--format=%s', '-3', b)).toContain('a work'); // brought to origin's tip first
    expect(originTip(b)).toBe(git(t.b, 'rev-parse', b));
    expect(git(t.b, 'show', `${b}:intents/${id}-s${id}/metadata.yml`)).toContain('holder: ada@new-laptop');
    // a: its next push is rejected (origin moved), and after a fetch its spawn... is refused
    git(wt, 'commit', '-q', '--allow-empty', '-m', 'a more');
    const before = originTip(b);
    const rej = run(t.a, 'push-branch.mjs', [String(id)]);
    expect(rej.status).toBe(1);
    expect(rej.stderr).toContain('rejected');
    expect(originTip(b)).toBe(before);
    git(t.a, 'fetch', '-q', 'origin');
    const refused = run(t.a, 'push-branch.mjs', [String(id)]);
    expect(refused.status).toBe(1);
    expect(refused.stderr).toContain('held by ada@new-laptop');
    git(t.a, 'worktree', 'remove', '--force', wt);
    const sp = run(t.a, 'spawn-intent.mjs', [String(id), '--no-install']);
    expect(sp.status).toBe(1);
    expect(sp.stderr).toContain('is held by ada@new-laptop');
  });

  it('the later merge of the branch into main is clean (both carry the same holder line)', () => {
    spawnedInA(id);
    const b = `fix/${id}-s${id}`;
    git(wtOf('a', id), 'commit', '-q', '--allow-empty', '-m', 'work');
    expect(run(t.a, 'push-branch.mjs', [String(id)]).status).toBe(0);
    mainReachesB();
    expect(run(t.b, 'hold.mjs', [String(id)]).status).toBe(0);
    git(t.b, 'merge', '--no-ff', '-q', '-m', 'merge', b);
    expect(git(t.b, 'show', `main:intents/${id}-s${id}/metadata.yml`)).toContain('holder: ada@new-laptop');
  });

  it('prints the stale text for a branch pushed more than 7 days ago', () => {
    spawnedInA(id);
    const b = `fix/${id}-s${id}`;
    const old = '2026-01-01T00:00:00Z';
    // move origin's tip to an old commit made in b's own clone, from the pushed tip
    git(t.b, 'fetch', '-q', 'origin');
    git(t.b, 'branch', b, `origin/${b}`);
    const wt = `${t.sandbox}/b/oldwt${id}`;
    git(t.b, 'worktree', 'add', '-q', wt, b);
    execOld(wt, old);
    git(wt, 'push', '-q', 'origin', b);
    const h = run(t.b, 'hold.mjs', [String(id)]);
    expect(h.status, h.stderr).toBe(0);
    expect(h.stdout).toMatch(/is stale: last pushed \d+d ago from ada@old-laptop/);
    expect(h.stdout).not.toContain('work there may be unpushed');
  });

  it('refuses a diverged branch with the commands and rewrites nothing', () => {
    spawnedInA(id);
    const b = `fix/${id}-s${id}`;
    git(t.b, 'fetch', '-q', 'origin');
    git(t.b, 'branch', b, `origin/${b}`);
    const wt = `${t.sandbox}/b/divwt${id}`;
    git(t.b, 'worktree', 'add', '-q', wt, b);
    git(wt, 'commit', '-q', '--allow-empty', '-m', 'b local only');
    git(wtOf('a', id), 'commit', '-q', '--allow-empty', '-m', 'a pushes');
    expect(run(t.a, 'push-branch.mjs', [String(id)]).status).toBe(0);
    const mainBefore = git(t.b, 'rev-parse', 'main');
    const localBefore = git(t.b, 'rev-parse', b);
    const r = run(t.b, 'hold.mjs', [String(id)]);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('have diverged');
    expect(r.stderr).toContain(`git log ${b}..origin/${b}`);
    expect(git(t.b, 'rev-parse', 'main')).toBe(mainBefore);
    expect(git(t.b, 'rev-parse', b)).toBe(localBefore);
    const sp = run(t.b, 'spawn-intent.mjs', [String(id), '--no-install']);
    expect(sp.status).toBe(1);
  });

  it('spawn refuses a diverged branch that nobody else holds: exit 1, have diverged, no worktree, both tips unchanged', () => {
    commitIntent(t.a, id, { status: 'accepted' });
    const b = `fix/${id}-s${id}`;
    const freeWt = `${t.sandbox}/a/free${id}`;
    git(t.a, 'worktree', 'add', '-q', '-b', b, freeWt, 'main');
    git(freeWt, 'commit', '-q', '--allow-empty', '-m', 'first');
    git(t.a, 'push', '-q', 'origin', b);
    git(t.b, 'fetch', '-q', 'origin');
    git(t.b, 'branch', b, `origin/${b}`);
    const bWt = `${t.sandbox}/b/divwt${id}`;
    git(t.b, 'worktree', 'add', '-q', bWt, b);
    git(bWt, 'commit', '-q', '--allow-empty', '-m', 'b local only');
    git(t.b, 'worktree', 'remove', '--force', bWt);
    git(freeWt, 'commit', '-q', '--allow-empty', '-m', 'a pushes');
    git(t.a, 'push', '-q', 'origin', b);
    git(t.b, 'fetch', '-q', 'origin');
    const localBefore = git(t.b, 'rev-parse', b);
    const remoteBefore = git(t.origin, 'rev-parse', `refs/heads/${b}`);
    const mainBefore = git(t.b, 'rev-parse', 'main');
    const r = run(t.b, 'spawn-intent.mjs', [String(id), '--no-install']);
    expect(r.status, r.stdout).toBe(1);
    expect(r.stderr).toContain('have diverged');
    expect(r.stderr).toContain(`git log ${b}..origin/${b}`);
    expect(git(t.b, 'rev-parse', 'main')).toBe(mainBefore); // nothing created before the refusal
    expect(existsSync(wtOf('b', id))).toBe(false);
    expect(git(t.b, 'rev-parse', b)).toBe(localBefore);
    expect(git(t.origin, 'rev-parse', `refs/heads/${b}`)).toBe(remoteBefore);
  });

  it('spawn in b adopts origin\'s branch (no local branch) when the holder is free, and fast-forwards a local branch behind it', () => {
    // an unheld intent pushed from a (made with the helper, without spawn's holder claim)
    commitIntent(t.a, id, { status: 'accepted' });
    const b = `fix/${id}-s${id}`;
    git(t.a, 'worktree', 'add', '-q', '-b', b, `${t.sandbox}/a/free${id}`, 'main');
    git(`${t.sandbox}/a/free${id}`, 'commit', '-q', '--allow-empty', '-m', 'first');
    git(t.a, 'push', '-q', 'origin', b);
    git(t.b, 'fetch', '-q', 'origin');
    const r = run(t.b, 'spawn-intent.mjs', [String(id), '--no-install']);
    expect(r.status, r.stderr).toBe(0);
    expect(git(t.b, 'config', '--get', `branch.${b}.remote`)).toBe('origin');
    expect(git(t.b, 'log', '-1', '--format=%s', b)).toBe('first');
    git(t.b, 'worktree', 'remove', '--force', wtOf('b', id));
    // a pushes one more, b's local branch is behind: fast-forwarded
    git(`${t.sandbox}/a/free${id}`, 'commit', '-q', '--allow-empty', '-m', 'second');
    git(t.a, 'push', '-q', 'origin', b);
    const r2 = run(t.b, 'spawn-intent.mjs', [String(id), '--no-install']);
    expect(r2.status, r2.stderr).toBe(0);
    expect(git(t.b, 'log', '-1', '--format=%s', b)).toBe('second');
  });
});

/** An empty commit whose author and committer dates are `date` (the age is read from the committer date). */
function execOld(wt, date) {
  gitWith(wt, { GIT_COMMITTER_DATE: date, GIT_AUTHOR_DATE: date }, 'commit', '-q', '--allow-empty', '-m', 'old');
}
