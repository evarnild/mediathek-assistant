import { describe, it } from 'node:test';
import { each, expect } from './expect.mjs';
import { ageText, divergedProblem, holderHere, holderParts, notReachedLine, pickCopy, pushedColumn, staleDays, stamp, whereOf } from './branch-copy-lib.mjs';

describe('pickCopy', () => {
  each([
    ['equal', { local: 'a', remote: 'a', ahead: 0, behind: 0 }, { ref: 'local', remote: { ahead: 0, behind: 0 }, note: null }],
    ['local only', { local: 'a', remote: null }, { ref: 'local', remote: null, note: null }],
    ['remote only', { local: null, remote: 'b' }, { ref: 'remote', remote: { ahead: 0, behind: 0 }, note: null }],
    ['local ahead 2', { local: 'a', remote: 'b', ahead: 2, behind: 0 }, { ref: 'local', remote: { ahead: 2, behind: 0 }, note: 'unpushed 2' }],
    ['origin ahead 3', { local: 'a', remote: 'b', ahead: 0, behind: 3 }, { ref: 'remote', remote: { ahead: 0, behind: 3 }, note: 'behind origin 3' }],
    ['diverged', { local: 'a', remote: 'b', ahead: 1, behind: 1 }, { ref: 'remote', remote: { ahead: 1, behind: 1 }, note: 'diverged' }],
    ['neither', { local: null, remote: null }, { ref: null, remote: null, note: null }],
  ])('%s', (_n, input, want) => expect(pickCopy(input)).toEqual(want));
});

describe('holderHere and whereOf', () => {
  it('uses the copy first, then main, then origin/main when main is behind', () => {
    expect(holderHere({ copyHolder: 'a@x', mainHolder: 'b@y' })).toBe('a@x');
    expect(holderHere({ copyHolder: null, mainHolder: 'b@y', originMainHolder: 'c@z' })).toBe('b@y');
    expect(holderHere({ copyHolder: null, mainHolder: 'b@y', originMainHolder: 'c@z', mainBehindOrigin: true })).toBe('c@z');
    expect(holderHere({ copyHolder: null, mainHolder: null, originMainHolder: null })).toBeNull();
  });
  it('here, elsewhere, and null for nobody (never elsewhere)', () => {
    expect(whereOf('ada@a', 'ada@a')).toBe('here');
    expect(whereOf('ada@b', 'ada@a')).toBe('elsewhere');
    expect(whereOf(null, 'ada@a')).toBeNull();
    expect(whereOf('ada@b', null)).toBeNull();
  });
});

describe('staleDays', () => {
  const DAY = 86400;
  const base = { where: 'elsewhere', status: 'accepted', nowUnix: 100 * DAY };
  it('is null at 7 days minus a second, 8 at 7 days plus a second', () => {
    expect(staleDays({ ...base, tipUnix: 100 * DAY - (7 * DAY - 1) })).toBeNull();
    expect(staleDays({ ...base, tipUnix: 100 * DAY - (7 * DAY + 1) })).toBe(8);
    expect(staleDays({ ...base, tipUnix: 100 * DAY - 20 * DAY })).toBe(20);
  });
  it('is null when the intent is here or finished', () => {
    expect(staleDays({ ...base, where: 'here', tipUnix: 0 })).toBeNull();
    expect(staleDays({ ...base, status: 'done', tipUnix: 0 })).toBeNull();
    expect(staleDays({ ...base, status: 'abandoned', tipUnix: 0 })).toBeNull();
  });
});

describe('texts', () => {
  it('ageText', () => {
    expect([ageText(30), ageText(3600 * 5 + 5), ageText(86400 * 3)]).toEqual(['0m', '5h', '3d']);
  });
  it('the diverged Problems line is B8 verbatim', () => {
    expect(divergedProblem('27', 'feat/27-x')).toBe('\u00a727: feat/27-x and origin/feat/27-x have diverged; nothing is forced, decide which to keep');
  });
  it('pushedColumn', () => {
    expect([pushedColumn({ ahead: 0, behind: 0 }), pushedColumn({ ahead: 2, behind: 0 }), pushedColumn({ ahead: 0, behind: 1 }), pushedColumn({ ahead: 1, behind: 1 }), pushedColumn(null)]).toEqual(['=', '\u21912', '\u21931', 'diverged', 'none']);
  });
  it('holderParts', () => {
    expect(holderParts({ holder: 'ada@new-laptop', where: 'elsewhere', remote: { ahead: 0, behind: 1 } })).toEqual(['held ada@new-laptop', 'elsewhere', 'behind origin 1']);
    expect(holderParts({ holder: null, where: null, remote: null })).toEqual(['held by nobody']);
    expect(holderParts({ holder: 'a@b', where: 'elsewhere', remote: null, staleDays: 9 })).toEqual(['held a@b', 'elsewhere', 'stale 9d']);
  });
  it('B7 line and stamp', () => {
    expect(notReachedLine('timed out', '2026-12-21T10:05Z')).toBe('origin not reached (timed out); remote branches as last fetched 2026-12-21T10:05Z');
    expect(notReachedLine('x', null)).toContain('never');
    expect(stamp(Date.UTC(2026, 11, 21, 10, 5, 59))).toBe('2026-12-21T10:05Z');
  });
});
