import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { isKnownStop, NEEDS_ANSWER, parseAutoColumn, stopKind } from './stops-lib.mjs';

describe('stopKind', () => {
  const cases = [
    [null, 'none'],
    ['', 'none'],
    ['spec questions', 'needs-answer'],
    ['decision needed', 'needs-answer'],
    ['spec or plan amendment needed', 'needs-answer'],
    ['critical finding', 'needs-answer'],
    ['plan exists unapproved, owner decides', 'needs-answer'],
    ['plan found the spec incomplete', 'needs-answer'],
    ['spec drafted, waiting for spec_accepted', 'spec-gate'],
    ['live check owed', 'live-check'],
    ['escalate, owner reads the diff', 'diff-read'],
    ['out of rounds, open findings below', 'by-hand'],
    ['blocked by 110', 'blocker'],
    ['blocked_by record broken', 'blocker'],
    ['ready for /deliver', 'ready'],
    ['red verify', 'red'],
    ['red check:intent', 'red'],
    ['agent error', 'red'],
    ['re-check mismatch', 'red'],
    ['live check mismatch', 'red'],
    ['ship dry-run blocked', 'red'],
    ['worktree held by another session', 'red'],
    ['too many sessions', 'red'],
    ['something nobody listed', 'red'],
  ];
  for (const [reason, kind] of cases) it(`${JSON.stringify(reason)} is ${kind}`, () => expect(stopKind(reason)).toBe(kind));

  it('every reason the auto skill writes is in a list', () => {
    const text = readFileSync(new URL('../.claude/skills/auto/SKILL.md', import.meta.url), 'utf8').replace(/\s+/g, ' ');
    const reasons = [...text.matchAll(/auto_stopped: `?([^`<]+?)(?:`| \(| and |\.|$)/g)].map((m) => m[1].trim());
    expect(reasons.length).toBeGreaterThan(8);
    for (const r of reasons) {
      if (/^(<reason>|empty)/.test(r)) continue;
      expect(isKnownStop(r), r).toBe(true);
    }
  });
  it('the two push stops are known stops', () => {
    expect(isKnownStop('branch push rejected')).toBe(true);
    expect(isKnownStop('branch push refused')).toBe(true);
  });
  it('the needs-answer list keeps "critical finding"', () => expect(NEEDS_ANSWER).toContain('critical finding'));
});

describe('parseAutoColumn', () => {
  it('reads the queue column', () => {
    expect(parseAutoColumn('')).toEqual({ authorized: false, round: null, stopped: null });
    expect(parseAutoColumn(undefined)).toEqual({ authorized: false, round: null, stopped: null });
    expect(parseAutoColumn('auto')).toEqual({ authorized: true, round: null, stopped: null });
    expect(parseAutoColumn('auto · r2')).toEqual({ authorized: true, round: 2, stopped: null });
    expect(parseAutoColumn('auto · r2 · live check owed')).toEqual({ authorized: true, round: 2, stopped: 'live check owed' });
    expect(parseAutoColumn('auto · r1 · a · b')).toEqual({ authorized: true, round: 1, stopped: 'a · b' });
    expect(parseAutoColumn('auto · blocked by 110')).toEqual({ authorized: true, round: null, stopped: 'blocked by 110' });
  });
});
