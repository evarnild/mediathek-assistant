import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { blockerIds, canMove, drainScope, nextLaunches } from './drain-lib.mjs';

const entry = (id, over = {}) => ({ id, status: 'accepted', gates: 'I·S·P', auto: '', merged: null, blocked_by: [], blocked_by_open: [], ...over });

describe('canMove', () => {
  it('moves an accepted intent with no stop', () => {
    expect(canMove(entry(111))).toBe(true);
    expect(canMove(entry(111, { auto: 'auto · r1' }))).toBe(true);
  });
  it('does not move a draft', () => {
    expect(canMove(entry(111, { status: 'draft', gates: '-·-·-' }))).toBe(false);
  });
  it('does not move one whose intent_accepted is not recorded', () => {
    expect(canMove(entry(111, { gates: '-·S·P' }))).toBe(false);
  });
  it('does not move one with an open blocker', () => {
    expect(canMove(entry(111, { blocked_by_open: [110] }))).toBe(false);
  });
  it('does not move a merged, abandoned or deferred one', () => {
    expect(canMove(entry(111, { status: 'done', merged: 'abc1234' }))).toBe(false);
    expect(canMove(entry(111, { merged: 'abc1234' }))).toBe(false);
    expect(canMove(entry(111, { status: 'abandoned' }))).toBe(false);
    expect(canMove(entry(111, { status: 'deferred' }))).toBe(false);
  });
  for (const stop of [
    'spec questions',
    'decision needed',
    'spec or plan amendment needed',
    'critical finding',
    'plan exists unapproved, owner decides',
    'plan found the spec incomplete',
    'spec drafted, waiting for spec_accepted',
    'live check owed',
    'escalate, owner reads the diff',
    'out of rounds, open findings below',
    'red verify',
    'agent error',
  ]) {
    it(`does not move a stop at "${stop}"`, () => expect(canMove(entry(111, { gates: 'I·-·-', auto: `auto · r1 · ${stop}` }))).toBe(false));
  }
  it('does not move a draft that already has intent_accepted recorded (M2: the draft guard)', () => {
    expect(canMove(entry(111, { status: 'draft', gates: 'I·-·-' }))).toBe(false);
    expect(drainScope([entry(111, { status: 'draft', gates: 'I·-·-' })])).toEqual([]);
  });
  it('does not move a broken blocked_by record, which only the owner fixing it clears', () => {
    expect(canMove(entry(111, { auto: 'auto · blocked_by record broken' }))).toBe(false);
    expect(canMove(entry(111, { auto: 'auto · r1 · blocked_by record broken: cycle' }))).toBe(false);
  });
  it('moves a stop whose gate is now recorded', () => {
    expect(canMove(entry(111, { gates: 'I·S·-', auto: 'auto · spec drafted, waiting for spec_accepted' }))).toBe(true);
    expect(canMove(entry(111, { gates: 'I·-·-', auto: 'auto · spec drafted, waiting for spec_accepted' }))).toBe(false);
    expect(canMove(entry(111, { live_checked: true, auto: 'auto · r1 · live check owed' }))).toBe(true);
    expect(canMove(entry(111, { live_checked: false, auto: 'auto · r1 · live check owed' }))).toBe(false);
  });
  it('moves a ready intent for the dry run once per drain, and again after main moves', () => {
    const ready = entry(111, { auto: 'auto · r2 · ready for /deliver' });
    expect(canMove(ready, { mainTip: 'aaa' })).toBe(true); // not yet dry-run this drain
    expect(canMove(ready, { dryRun: { 111: 'aaa' }, mainTip: 'aaa' })).toBe(false);
    expect(canMove(ready, { dryRun: { 111: 'aaa' }, mainTip: 'bbb' })).toBe(true);
    expect(canMove(ready, { dryRun: { 112: 'aaa' }, mainTip: 'aaa' })).toBe(true);
  });
  it('moves a blocker stop whose blockers are merged, and a ready one', () => {
    expect(canMove(entry(111, { auto: 'auto · blocked by 110' }))).toBe(true);
    expect(canMove(entry(111, { auto: 'auto · blocked by 110', blocked_by_open: [110] }))).toBe(false);
    expect(canMove(entry(111, { auto: 'auto · r2 · ready for /deliver' }))).toBe(true);
  });
  it('does not move one a foreign session holds', () => {
    expect(canMove(entry(111), { heldBy: [111] })).toBe(false);
    expect(canMove(entry(111), { heldBy: ['112'] })).toBe(true);
  });
  it('does not move one that is not named, when ids are given', () => {
    expect(canMove(entry(111), { namedIds: [112] })).toBe(false);
    expect(canMove(entry(111), { namedIds: ['111'] })).toBe(true);
  });
});

describe('drainScope', () => {
  const all = [
    entry(5),
    entry(3, { status: 'draft', gates: '-·-·-' }),
    entry(2, { status: 'done', merged: 'abc1234' }),
    entry(4, { status: 'deferred' }),
    entry(6, { status: 'abandoned' }),
    entry(8, { auto: 'auto · r1 · live check owed' }),
    entry(7, { blocked_by_open: [5] }),
  ];
  it('is the accepted, unmerged intents, ascending, whatever their stop', () => {
    expect(drainScope(all)).toEqual([5, 7, 8]);
  });
  it('narrows to the named ids', () => {
    expect(drainScope(all, [7, '8', 3, 2])).toEqual([7, 8]);
  });
});

describe('nextLaunches', () => {
  const m = [entry(114), entry(112), entry(113)];
  it('never exceeds three open runs', () => {
    expect(nextLaunches(m, { openRuns: 2 }).launches.map((e) => e.id)).toEqual([112]);
    expect(nextLaunches(m, { openRuns: 3 }).launches).toEqual([]);
    expect(nextLaunches(m, { openRuns: 7 }).launches).toEqual([]);
    expect(nextLaunches(m, { openRuns: 0 }).launches.map((e) => e.id)).toEqual([112, 113, 114]);
    expect(nextLaunches([...m, entry(115), entry(116), entry(117)], { openRuns: 0 }).launches).toHaveLength(3);
  });
  it('starts a blocker before a lower id, then by id', () => {
    const blockers = blockerIds([entry(120, { blocked_by: [{ id: 114, reason: '' }] }), ...m]);
    expect([...blockers]).toEqual(['114']);
    expect(nextLaunches(m, { openRuns: 0, blockers }).launches.map((e) => e.id)).toEqual([114, 112, 113]);
    expect(nextLaunches(m, { openRuns: 1, blockers }).launches.map((e) => e.id)).toEqual([114, 112]);
  });
  it('says no heavy step while one runs', () => {
    expect(nextLaunches(m, { openRuns: 0, heavyRunning: true }).heavyAllowed).toBe(false);
    expect(nextLaunches(m, { openRuns: 0 }).heavyAllowed).toBe(true);
  });
});

describe('blockerIds', () => {
  it('ignores blockers listed only by merged or stopped intents', () => {
    const b = [{ id: 9, reason: '' }];
    expect(blockerIds([entry(1, { status: 'done', blocked_by: b }), entry(2, { status: 'deferred', blocked_by: b })]).size).toBe(0);
  });
});

describe('the drain honours holder:', () => {
  const me = 'ada@desk';
  it('skips an intent another person holds: not in scope, never moves', () => {
    const held = entry(111, { holder: 'ana@laptop' });
    expect(canMove(held, { me })).toBe(false);
    expect(drainScope([held, entry(112)], [], me)).toEqual([112]);
  });
  it('moves an unheld intent and one held by me', () => {
    expect(canMove(entry(111, { holder: null }), { me })).toBe(true);
    expect(canMove(entry(111, { holder: me }), { me })).toBe(true);
    expect(drainScope([entry(111, { holder: me }), entry(112, { holder: null }), entry(113, { holder: 'ana@laptop' })], [], me)).toEqual([111, 112]);
  });
  it('judges no holder without me (as before)', () => {
    expect(canMove(entry(111, { holder: 'ana@laptop' }))).toBe(true);
    expect(drainScope([entry(111, { holder: 'ana@laptop' })])).toEqual([111]);
  });
});
