import { describe, it } from 'node:test';
import { each, expect } from './expect.mjs';
import { classifyPush, pushPlan } from './push-branch-lib.mjs';

const B = 'feat/27-x';
const ok = { ok: true, who: 'ada@old-laptop' };
const mine = { state: 'mine', holder: 'ada@old-laptop', message: null };
const base = { id: '27', branch: B, intentBranch: B, verdict: mine, hasOrigin: true, who: ok, hasUpstream: true };
const FORBIDDEN = /^(--force|--force-with-lease|--mirror|--all|--tags|--delete|\+)/;

describe('pushPlan', () => {
  it('is exactly one explicit refspec to origin', () => {
    expect(pushPlan(base)).toEqual({ args: ['push', 'origin', 'refs/heads/feat/27-x:refs/heads/feat/27-x'] });
  });
  it('adds --set-upstream the first time, and only then', () => {
    expect(pushPlan({ ...base, hasUpstream: false })).toEqual({ args: ['push', '--set-upstream', 'origin', 'refs/heads/feat/27-x:refs/heads/feat/27-x'] });
  });
  it('never carries a force, mirror, all, tags, delete or + refspec', () => {
    for (const hasUpstream of [true, false]) {
      const { args } = pushPlan({ ...base, hasUpstream });
      for (const a of args) expect(a).not.toMatch(FORBIDDEN);
    }
  });
  each([
    ['main', { branch: 'main' }, 'never pushed'],
    ['stable', { branch: 'stable' }, 'never pushed'],
    ['another intent branch', { branch: 'feat/28-y' }, "not intent \u00a727's branch"],
    ['a holder elsewhere', { verdict: { state: 'other', holder: 'ada@new-laptop', message: '\u00a727 is held by ada@new-laptop' } }, 'held by ada@new-laptop'],
    ['a failing whoami', { who: { ok: false, error: 'git config user.email is not set' } }, 'cannot tell who'],
  ])('refuses %s with its own message', (_n, over, text) => {
    const r = pushPlan({ ...base, ...over });
    expect(r.args).toBeUndefined();
    expect(r.refused).toContain(text);
  });
  it('skips, and does not refuse, when there is no origin; another refusal still comes first', () => {
    const r = pushPlan({ ...base, hasOrigin: false });
    expect(r.args).toBeUndefined();
    expect(r.refused).toBeUndefined();
    expect(r.skipped).toContain('no remote named origin');
    expect(pushPlan({ ...base, hasOrigin: false, branch: 'main' }).refused).toContain('never pushed');
  });
  it('lets a free intent through (empty holder)', () => {
    expect(pushPlan({ ...base, verdict: { state: 'free', holder: null, message: null } }).args).toBeDefined();
  });
});

describe('classifyPush', () => {
  const rejected = ' ! [rejected]        feat/27-x -> feat/27-x (fetch first)\nerror: failed to push some refs';
  it('reads a rejection as rejected (1) with the commands and never forced', () => {
    const r = classifyPush({ code: 1, stderr: rejected, branch: B });
    expect(r).toMatchObject({ kind: 'rejected', code: 1 });
    expect(r.text).toContain('git log feat/27-x..origin/feat/27-x');
    expect(r.text).toContain('never forces');
  });
  it('reads an unreachable origin as exit 3, its nearest neighbour', () => {
    const r = classifyPush({ code: 128, stderr: 'fatal: Could not read from remote repository.', branch: B });
    expect(r).toMatchObject({ kind: 'origin not reached', code: 3 });
    expect(r.text).toContain('next push-branch will carry');
  });
  it('is up to date when git says so, or the tip did not move', () => {
    expect(classifyPush({ code: 0, stderr: 'Everything up-to-date', before: 'a'.repeat(40), after: 'b'.repeat(40), branch: B }).kind).toBe('up to date');
    expect(classifyPush({ code: 0, stderr: '', before: 'a'.repeat(40), after: 'a'.repeat(40), branch: B }).kind).toBe('up to date');
  });
  it('reports old..new, or (new) for a first push', () => {
    expect(classifyPush({ code: 0, before: 'aaaaaaa1', after: 'bbbbbbb2', branch: B }).text).toContain('aaaaaaa..bbbbbbb');
    expect(classifyPush({ code: 0, before: null, after: 'bbbbbbb2', branch: B }).text).toContain('(new) bbbbbbb');
  });
});
