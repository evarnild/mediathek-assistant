import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { behindRows, formatInbox, inboxItems, waitingSection } from './inbox-lib.mjs';

const entry = (id, over = {}) => ({ id, title: `T${id}`, status: 'in-review', gates: 'I·S·P', auto: '', merged: null, blocked_by: [], blocked_by_open: [], ...over });
const at = (id, stop, over = {}) => entry(id, { auto: `auto · r1 · ${stop}`, ...over });

describe('inboxItems', () => {
  it('maps each stop kind to its answer words and rank', () => {
    const items = inboxItems([
      at(1, 'spec drafted, waiting for spec_accepted', { gates: 'I·-·-' }),
      at(2, 'decision needed'),
      at(3, 'escalate, owner reads the diff'),
      at(4, 'live check owed'),
      at(5, 'out of rounds, open findings below'),
      at(6, 'ready for /deliver'),
      entry(7),
      entry(8, { blocked_by_open: [6] }),
      at(9, 'red verify'),
    ]);
    const by = Object.fromEntries(items.map((i) => [i.id, i]));
    expect(by[1]).toMatchObject({ answer: 'spec accepted 1', rank: 3, kind: 'spec-gate' });
    expect(by[2]).toMatchObject({ answer: 'answer in review.md → Findings, then `/drain`', rank: 2 });
    expect(by[3]).toMatchObject({ answer: 'read the diff, then /auto 3', rank: 2 });
    expect(by[4]).toMatchObject({ answer: 'live check approved 4, then /deliver 4', rank: 4 });
    expect(by[5]).toMatchObject({ answer: 'say how to continue §5 by hand', rank: 5 });
    expect(by[6]).toMatchObject({ answer: '/deliver 6', rank: 6 });
    expect(by[7]).toMatchObject({ answer: 'say /drain or /auto 7', rank: 7, stop: 'no run yet' });
    expect(by[8]).toMatchObject({ answer: '/auto 8 after §6 merges', rank: 7 });
    expect(by[9]).toMatchObject({ answer: 'say the cause is cleared, then `/drain`', rank: 2 });
  });

  it('names the file to answer in by stop', () => {
    const answer = (stop) => inboxItems([at(1, stop)])[0].answer;
    expect(answer('spec questions')).toBe('answer in spec.md → Decisions, then `/drain`');
    expect(answer('plan found the spec incomplete')).toBe('answer in plan.md → Decisions, then `/drain`');
    expect(answer('plan exists unapproved')).toBe('approve plan.md (`plan_approved`) or say redraft, then `/drain`');
    for (const s of ['decision needed', 'critical finding', 'spec or plan amendment needed']) {
      expect(answer(s)).toBe('answer in review.md → Findings, then `/drain`');
    }
  });

  it('orders: unblock, spec, live check, by hand, delivery, uncovered, rebase', () => {
    const entries = [entry(7), at(6, 'ready for /deliver'), at(5, 'out of rounds'), at(4, 'live check owed'), at(3, 'spec drafted', { gates: 'I·-·-' }), at(2, 'critical finding')];
    expect(inboxItems(entries, { behind: [{ id: 3, behind: 2 }] }).map((i) => `${i.id}:${i.kind}`)).toEqual([
      '2:needs-answer',
      '3:spec-gate',
      '4:live-check',
      '5:by-hand',
      '6:ready',
      '7:uncovered',
      '3:behind',
    ]);
  });

  it('lists a blocker of another open intent first, and blockers before the intents they block', () => {
    const entries = [
      at(105, 'decision needed'),
      at(121, 'ready for /deliver', { blocked_by: [{ id: 120, reason: '' }], blocked_by_open: [120] }),
      at(120, 'ready for /deliver'),
      at(119, 'ready for /deliver'),
    ];
    expect(inboxItems(entries).map((i) => i.id)).toEqual([120, 105, 119, 121]);
    expect(inboxItems(entries)[0].rank).toBe(1);
  });

  it('orders a chain by open ancestors when ids disagree', () => {
    const entries = [
      at(130, 'ready for /deliver', { blocked_by_open: [125], blocked_by: [{ id: 125, reason: '' }] }),
      at(125, 'ready for /deliver', { blocked_by: [{ id: 140, reason: '' }], blocked_by_open: [140] }),
      at(140, 'ready for /deliver'),
    ];
    expect(inboxItems(entries).map((i) => i.id)).toEqual([140, 125, 130]);
  });

  it('skips what the drain moves, what waits for a merge, and what is not open', () => {
    const entries = [
      entry(1, { auto: 'auto · r1' }),
      entry(2, { auto: 'auto · blocked by 9', blocked_by_open: [9] }),
      entry(3, { status: 'done', merged: 'abc1234', auto: 'auto · ready for /deliver' }),
      entry(4, { status: 'draft', gates: 'I·-·-' }),
    ];
    expect(inboxItems(entries)).toEqual([]);
  });

  it('adds a rebase item only for an open intent that is behind', () => {
    const entries = [entry(1, { auto: 'auto · r1' }), entry(2, { status: 'done', merged: 'x' })];
    const got = inboxItems(entries, { behind: [{ id: 1, behind: 3 }, { id: 2, behind: 1 }, { id: 99, behind: 1 }, { id: 1, behind: 0 }] });
    expect(got.map((i) => [i.id, i.answer])).toEqual([[1, 'rebase 1']]);
  });

  it('carries a live-check page link only for a live-check stop', () => {
    const entries = [at(4, 'live check owed'), at(6, 'ready for /deliver')];
    const got = inboxItems(entries, { reviewLinks: { 4: 'https://example.test/p', 6: 'https://example.test/q' } });
    expect(got.find((i) => i.id === 4).link).toBe('https://example.test/p');
    expect(got.find((i) => i.id === 6).link).toBeUndefined();
  });
});

describe('inboxItems after the review round', () => {
  it('lists a broken blocked_by record with the words to fix it', () => {
    const got = inboxItems([at(5, 'blocked_by record broken')]);
    expect(got).toHaveLength(1);
    expect(got[0]).toMatchObject({ kind: 'broken-record', answer: "fix `blocked_by` in §5's metadata.yml, then `/drain`", rank: 2 });
  });
  it('drops a stop whose gate is recorded', () => {
    const entries = [
      at(1, 'spec drafted', { gates: 'I·S·-' }),
      at(2, 'spec drafted', { gates: 'I·-·-' }),
      at(3, 'live check owed', { live_checked: true }),
      at(4, 'live check owed'),
    ];
    expect(inboxItems(entries).map((i) => i.id)).toEqual([2, 4]);
  });
  it('lists a draft that awaits intent_accepted, not one that has it', () => {
    const got = inboxItems([entry(8, { status: 'draft', gates: '-·-·-' }), entry(9, { status: 'draft', gates: 'I·-·-' })]);
    expect(got.map((i) => [i.id, i.answer, i.rank])).toEqual([[8, 'accept 8', 7]]);
  });
  it('lists a session in needs you at rank 2', () => {
    const sessions = [
      { id: 3, session: { state: 'needs you', detail: 'permission prompt' } },
      { id: 4, session: { state: 'idle', detail: '' } },
      { id: 99, session: { state: 'needs you', detail: '' } },
    ];
    const got = inboxItems([entry(3, { auto: 'auto · r1' }), entry(4, { auto: 'auto · r1' })], { sessions });
    expect(got.map((i) => [i.id, i.answer, i.rank, i.kind])).toEqual([[3, 'answer the session for §3', 2, 'needs-you']]);
    expect(got[0].stop).toContain('permission prompt');
  });
});

describe('behind and holder', () => {
  it('lists only the held item for an intent another person holds that is also behind', () => {
    const e = [entry(5, { holder: 'ana@laptop' })];
    expect(inboxItems(e, { me: 'ada@new-laptop', behind: [{ id: 5, behind: 3 }] }).map((i) => i.kind)).toEqual(['held']);
    expect(inboxItems(e, { behind: [{ id: 5, behind: 3 }] }).map((i) => i.kind)).toContain('behind');
  });
});

describe('behindRows', () => {
  const e = (id, over = {}) => ({ ...entry(id, { auto: 'auto · r1' }), type: 'feature', slug: `s${id}`, ...over });
  it('counts each open intent against its branch, skipping missing branches and closed intents', () => {
    const seen = [];
    const counts = { 'feat/1-s1': 3, 'feat/2-s2': 0 };
    const rows = behindRows([e(1), e(2), e(3), e(4, { status: 'done', merged: 'x' })], (b) => {
      seen.push(b);
      return b in counts ? counts[b] : Number.NaN;
    });
    expect(rows).toEqual([{ id: 1, behind: 3 }, { id: 2, behind: 0 }]);
    expect(seen).toEqual(['feat/1-s1', 'feat/2-s2', 'feat/3-s3']);
    expect(inboxItems([e(1)], { behind: rows }).map((i) => i.answer)).toEqual(['rebase 1']);
  });
});

describe('formatInbox', () => {
  it('says nothing waits for an empty list', () => {
    expect(formatInbox([])).toBe('Nothing waits on you.');
  });
  it('prints the same items the JSON holds', () => {
    const items = inboxItems([at(4, 'live check owed')], { reviewLinks: { 4: 'https://example.test/p' } });
    const text = formatInbox(items);
    for (const part of [`§${items[0].id}`, items[0].title, items[0].stop, items[0].answer, items[0].link]) expect(text).toContain(part);
  });
});

describe('waitingSection (npm run sessions)', () => {
  it('is empty when nothing waits, so the section is omitted', () => {
    expect(waitingSection([])).toBe('');
  });
  it('has a heading, then the same list as the inbox', () => {
    const items = inboxItems([at(4, 'live check owed')]);
    expect(waitingSection(items)).toBe(`Waiting on you\n${formatInbox(items)}`);
  });
});

describe('inboxItems and holder:', () => {
  const me = 'ada@desk';
  it('lists an intent another person holds as held, with the hold command, instead of its stop', () => {
    const got = inboxItems([at(4, 'live check owed', { holder: 'ana@laptop' })], { me });
    expect(got).toHaveLength(1);
    expect(got[0]).toMatchObject({ id: 4, kind: 'held', stop: 'held by ana@laptop', answer: 'npm run hold -- 4' });
  });
  it('keeps the stop of an intent held by me, or unheld', () => {
    const got = inboxItems([at(4, 'live check owed', { holder: me }), at(5, 'live check owed', { holder: null })], { me });
    expect(got.map((i) => `${i.id}:${i.kind}`)).toEqual(['4:live-check', '5:live-check']);
  });
  it('lists an unstopped held intent too (the drain would otherwise move it)', () => {
    expect(inboxItems([entry(6, { holder: 'ana@laptop' })], { me }).map((i) => i.kind)).toEqual(['held']);
    expect(inboxItems([entry(6, { holder: 'ana@laptop' })]).map((i) => i.kind)).toEqual(['uncovered']);
  });
});
