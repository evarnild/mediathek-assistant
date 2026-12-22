// The git half of reading origin's copy of each intent branch, two clones.
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after as afterAll, before as beforeAll, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import * as io from './branch-copy-io.mjs';
import { assertInTemp, commitIntent, git, makeTwoClones } from './test-support/two-clones.mjs';

// The library runs git in whatever cwd it is given: none of these calls may leave the temp dir.
const guarded = (fn) => (cwd, ...rest) => {
  assertInTemp(cwd);
  return fn(cwd, ...rest);
};
const { bringToOrigin, describeBranch, fetchOrigin, holderFor, intentRefs, lastFetch } = Object.fromEntries(
  ['bringToOrigin', 'describeBranch', 'fetchOrigin', 'holderFor', 'intentRefs', 'lastFetch'].map((k) => [k, guarded(io[k])]),
);

let t;
let wtA;
let wtB;
beforeAll(() => {
  // the library reads git with process.env: keep the sandbox identity there too
  Object.assign(process.env, { GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@example.com', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@example.com' });
  t = makeTwoClones('h112-io-');
  wtA = join(t.sandbox, 'a', 'wt40');
  wtB = join(t.sandbox, 'b', 'wt40');
}, { timeout: 60_000 });
afterAll(() => t.cleanup(), { timeout: 60_000 });

describe('fetchOrigin', { timeout: 60_000 }, () => {
  it('prints nothing and skips when the clone has no origin', () => {
    const dir = mkdtempSync(join(tmpdir(), 'h112-noorigin-'));
    git(dir, 'init', '-q', '-b', 'main');
    expect(fetchOrigin(dir)).toEqual({ ok: true, skipped: true, line: null });
    rmSync(dir, { recursive: true, force: true });
  });
  it('--no-fetch skips; a fetch records its time; an unreachable origin gives B7 line and keeps the recorded time', () => {
    expect(fetchOrigin(t.b, { noFetch: true }).skipped).toBe(true);
    expect(fetchOrigin(t.b)).toMatchObject({ ok: true, skipped: false });
    expect(lastFetch(t.b)).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\dZ$/);
    // the recorded time is set to a fixed past instant, so the check cannot pass by the clock
    const file = join(git(t.b, 'rev-parse', '--path-format=absolute', '--git-common-dir'), 'mediathek-assistant-last-fetch');
    writeFileSync(file, '2020-01-01T00:00:00.000Z\n');
    expect(lastFetch(t.b)).toBe('2020-01-01T00:00Z');
    git(t.b, 'remote', 'set-url', 'origin', join(t.sandbox, 'missing.git'));
    try {
      const failed = fetchOrigin(t.b);
      expect(failed.ok).toBe(false);
      expect(failed.line).toMatch(/^origin not reached \(.+\); remote branches as last fetched 2020-01-01T00:00Z$/);
      expect(lastFetch(t.b)).toBe('2020-01-01T00:00Z');
    } finally {
      git(t.b, 'remote', 'set-url', 'origin', t.origin);
    }
    // a successful fetch after that records the new time
    expect(fetchOrigin(t.b).ok).toBe(true);
    expect(lastFetch(t.b)).not.toBe('2020-01-01T00:00Z');
  });
  it('says never when no fetch was recorded', () => {
    const dir = mkdtempSync(join(tmpdir(), 'h112-nofetch-'));
    try {
      git(dir, 'init', '-q', '-b', 'main');
      expect(lastFetch(dir)).toBeNull();
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});

describe('reading and moving branches', { timeout: 60_000 }, () => {
  it('describes a pushed intent in the other clone as elsewhere, from origin', () => {
    commitIntent(t.a, 40, { holder: 'ada@old-laptop' });
    git(t.a, 'worktree', 'add', '-q', '-b', 'fix/40-s40', wtA, 'main');
    git(t.a, 'push', '-q', 'origin', 'fix/40-s40');
    expect(fetchOrigin(t.b).ok).toBe(true);
    const d = describeBranch(t.b, '40', intentRefs(t.b).get('40'), { me: 'ada@new-laptop' });
    expect(d).toMatchObject({ branch: 'fix/40-s40', ref: 'origin/fix/40-s40', holder: 'ada@old-laptop', where: 'elsewhere', remote: { ahead: 0, behind: 0 } });
    expect(holderFor(t.b, '40', d.metadata)).toBe('ada@old-laptop');
  });

  it('bringToOrigin: created, same, fast-forwarded, local ahead, diverged, none', () => {
    expect(bringToOrigin(t.b, 'fix/999-none')).toEqual({ state: 'none' });
    expect(bringToOrigin(t.b, 'fix/40-s40')).toEqual({ state: 'created' });
    expect(bringToOrigin(t.b, 'fix/40-s40')).toEqual({ state: 'same' });
    // a pushes one more commit (from a's own worktree)
    expect(existsSync(wtA)).toBe(true);
    git(wtA, 'commit', '-q', '--allow-empty', '-m', 'more');
    git(wtA, 'push', '-q', 'origin', 'fix/40-s40');
    fetchOrigin(t.b);
    expect(bringToOrigin(t.b, 'fix/40-s40')).toEqual({ state: 'fast-forwarded' });
    expect(git(t.b, 'rev-parse', 'fix/40-s40')).toBe(git(t.b, 'rev-parse', 'origin/fix/40-s40'));
    // local ahead
    git(t.b, 'worktree', 'add', '-q', wtB, 'fix/40-s40');
    git(wtB, 'commit', '-q', '--allow-empty', '-m', 'local only');
    expect(bringToOrigin(t.b, 'fix/40-s40')).toEqual({ state: 'local ahead' });
    // a pushes again: now diverged
    git(wtA, 'commit', '-q', '--allow-empty', '-m', 'again');
    git(wtA, 'push', '-q', 'origin', 'fix/40-s40');
    fetchOrigin(t.b);
    expect(bringToOrigin(t.b, 'fix/40-s40')).toEqual({ state: 'diverged' });
    expect(git(wtB, 'log', '-1', '--format=%s')).toBe('local only');
  });

  it('fast-forwards inside the worktree that holds the branch, and refuses when it is dirty', () => {
    git(wtB, 'reset', '-q', '--hard', 'origin/fix/40-s40'); // back to origin's tip, then a moves on
    git(wtA, 'commit', '-q', '--allow-empty', '-m', 'third');
    git(wtA, 'push', '-q', 'origin', 'fix/40-s40');
    fetchOrigin(t.b);
    writeFileSync(join(wtB, 'dirty.txt'), 'x');
    git(wtB, 'add', 'dirty.txt');
    expect(bringToOrigin(t.b, 'fix/40-s40').state).toBe('dirty');
    git(wtB, 'reset', '-q', 'dirty.txt');
    rmSync(join(wtB, 'dirty.txt'));
    expect(bringToOrigin(t.b, 'fix/40-s40')).toEqual({ state: 'fast-forwarded' });
    expect(git(wtB, 'log', '-1', '--format=%s')).toBe('third');
    expect(git(wtB, 'status', '--porcelain')).toBe('');
  });
});
