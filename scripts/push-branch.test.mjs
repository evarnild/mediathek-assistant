// push-branch against two clones of a throwaway bare origin.
import { after as afterAll, before as beforeAll, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { commitIntent, git, gitTry, makeTwoClones, run } from './test-support/two-clones.mjs';

let t;
const originTip = (b) => gitTry(t.origin, 'rev-parse', '--verify', '--quiet', `refs/heads/${b}`);
beforeAll(() => {
  t = makeTwoClones('h112-pb-');
}, { timeout: 60_000 });
afterAll(() => t.cleanup(), { timeout: 60_000 });

describe('npm run push-branch', { timeout: 120_000 }, () => {
  it('pushes the intent branch, then reports up to date; a rival push makes it rejected and origin unchanged', () => {
    commitIntent(t.a, 27, { holder: 'ada@old-laptop' });
    git(t.a, 'branch', 'fix/27-s27');
    expect(originTip('fix/27-s27')).toBeNull();
    const first = run(t.a, 'push-branch.mjs', ['27']);
    expect(first.status, first.stderr).toBe(0);
    expect(first.stdout).toContain('pushed (new)');
    const tipA = git(t.a, 'rev-parse', 'fix/27-s27');
    expect(originTip('fix/27-s27')).toBe(tipA);
    expect(git(t.a, 'config', '--get', 'branch.fix/27-s27.remote')).toBe('origin');

    const again = run(t.a, 'push-branch.mjs', ['27']);
    expect(again.status).toBe(0);
    expect(again.stdout).toContain('up to date');

    // the other clone pushes a commit onto the same branch
    git(t.b, 'fetch', '-q', 'origin');
    git(t.b, 'branch', 'fix/27-s27', 'origin/fix/27-s27');
    git(t.b, 'worktree', 'add', '-q', '../wt27', 'fix/27-s27');
    git(`${t.b}/../wt27`, 'commit', '-q', '--allow-empty', '-m', 'from b');
    git(t.b, 'push', '-q', 'origin', 'fix/27-s27');
    const tipB = originTip('fix/27-s27');
    expect(tipB).not.toBe(tipA);

    git(t.a, 'commit', '-q', '--allow-empty', '-m', 'from a');
    // a's tracking ref is stale (it never fetched), so the push is rejected by origin
    const rej = run(t.a, 'push-branch.mjs', ['27']);
    expect(rej.status).toBe(1);
    expect(rej.stderr).toContain('rejected');
    expect(rej.stderr).toContain('git log fix/27-s27..origin/fix/27-s27');
    expect(originTip('fix/27-s27')).toBe(tipB);
  });

  it('refuses an intent that has no local branch, with exit 1', () => {
    const r = run(t.a, 'push-branch.mjs', ['99']);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('refused');
  });

  it('ends as origin not reached (exit 3) when origin cannot be reached, and pushes nothing', () => {
    commitIntent(t.a, 28, { holder: 'ada@old-laptop' });
    git(t.a, 'branch', 'fix/28-s28');
    git(t.a, 'remote', 'set-url', 'origin', `${t.sandbox}/missing.git`);
    const r = run(t.a, 'push-branch.mjs', ['28']);
    expect(r.status).toBe(3);
    expect(r.stderr).toContain('origin not reached');
    expect(originTip('fix/28-s28')).toBeNull();
    git(t.a, 'remote', 'set-url', 'origin', t.origin);
  });

  it('refuses an intent whose holder (on main) is the other computer', () => {
    commitIntent(t.a, 29, { holder: 'ada@new-laptop' });
    git(t.a, 'branch', 'fix/29-s29');
    const r = run(t.a, 'push-branch.mjs', ['29']);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('held by ada@new-laptop');
    expect(originTip('fix/29-s29')).toBeNull();
  });

  it('skips with exit 0 in a repository with no origin, so no run stops for it', () => {
    commitIntent(t.a, 30, { holder: 'ada@old-laptop' });
    git(t.a, 'branch', 'fix/30-s30');
    git(t.a, 'remote', 'rename', 'origin', 'elsewhere');
    const r = run(t.a, 'push-branch.mjs', ['30']);
    git(t.a, 'remote', 'rename', 'elsewhere', 'origin');
    expect(r.status, r.stderr).toBe(0);
    expect(r.stdout).toContain('skipped: no remote named origin');
    expect(originTip('fix/30-s30')).toBeNull();
  });
});
