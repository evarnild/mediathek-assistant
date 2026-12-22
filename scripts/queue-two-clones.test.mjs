// `npm run queue` across two clones of a throwaway origin.
import { after as afterAll, before as beforeAll, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { commitIntent, git, makeTwoClones, run } from './test-support/two-clones.mjs';

let t;
let wtA;
const queueJson = (cwd, ...extra) => JSON.parse(run(cwd, 'queue.mjs', ['--json', ...extra]).stdout);
const find = (data, id) => Object.values(data).flat().find((e) => e?.id === id);
beforeAll(() => {
  t = makeTwoClones('h112-q-');
  wtA = `${t.sandbox}/a/wt27`;
  commitIntent(t.a, 27, { holder: 'ada@old-laptop', status: 'accepted' });
  // a branch that is not merged: it has a commit main lacks
  git(t.a, 'worktree', 'add', '-q', '-b', 'fix/27-s27', wtA, 'main');
  git(wtA, 'commit', '-q', '--allow-empty', '-m', 'work');
  git(t.a, 'push', '-q', 'origin', 'fix/27-s27');
}, { timeout: 60_000 });
afterAll(() => t.cleanup(), { timeout: 60_000 });

describe('npm run queue with an origin', { timeout: 120_000 }, () => {
  it('--no-fetch does not fetch, so clone b does not see a pushed intent yet', () => {
    expect(find(queueJson(t.b, '--no-fetch'), 27)).toBeUndefined();
  });

  it('shows the intent a pushed in clone b as origin, elsewhere, with a holder', () => {
    const e = find(queueJson(t.b), 27);
    expect(e).toMatchObject({ source: 'origin', where: 'elsewhere', holder: 'ada@old-laptop', remote: { ahead: 0, behind: 0 } });
    const line = run(t.b, 'queue.mjs').stdout.split('\n').find((l) => l.includes('\u00a727 '));
    expect(line).toContain('held ada@old-laptop  elsewhere');
    expect(line).toMatch(/ origin$/);
  });

  it('clone a sees its own intent as here, and unpushed after a local commit', () => {
    expect(find(queueJson(t.a), 27)).toMatchObject({ source: 'branch', where: 'here' });
    git(wtA, 'commit', '-q', '--allow-empty', '-m', 'local');
    const e = find(queueJson(t.a), 27);
    expect(e.remote).toEqual({ ahead: 1, behind: 0 });
    expect(run(t.a, 'queue.mjs').stdout).toContain('unpushed 1');
  });

  it('origin ahead: shows origin\'s copy, behind origin; diverged adds the Problems line', () => {
    git(wtA, 'push', '-q', 'origin', 'fix/27-s27');
    git(t.b, 'fetch', '-q', 'origin');
    git(t.b, 'branch', 'fix/27-s27', 'origin/fix/27-s27');
    git(t.b, 'worktree', 'add', '-q', `${t.sandbox}/b/wt27`, 'fix/27-s27');
    git(`${t.sandbox}/b/wt27`, 'commit', '-q', '--allow-empty', '-m', 'from b');
    git(`${t.sandbox}/b/wt27`, 'push', '-q', 'origin', 'fix/27-s27');
    // a still has its old tip: behind origin 1 after a fetch
    const behind = find(queueJson(t.a), 27);
    expect(behind).toMatchObject({ source: 'origin', remote: { ahead: 0, behind: 1 } });
    expect(run(t.a, 'queue.mjs').stdout).toContain('behind origin 1');
    git(wtA, 'commit', '-q', '--allow-empty', '-m', 'a diverges');
    const data = queueJson(t.a);
    expect(find(data, 27).remote).toEqual({ ahead: 1, behind: 1 });
    expect(data.problems).toContain('\u00a727: fix/27-s27 and origin/fix/27-s27 have diverged; nothing is forced, decide which to keep');
  });

  it('an unreachable origin prints one line on stderr, keeps stdout JSON, and still lists', () => {
    git(t.b, 'remote', 'set-url', 'origin', `${t.sandbox}/missing.git`);
    const r = run(t.b, 'queue.mjs', ['--json']);
    expect(r.stderr).toMatch(/^origin not reached \(.*\); remote branches as last fetched \d{4}-\d\d-\d\dT\d\d:\d\dZ/);
    expect(find(JSON.parse(r.stdout), 27)).toBeDefined();
    git(t.b, 'remote', 'set-url', 'origin', t.origin);
  });
});
