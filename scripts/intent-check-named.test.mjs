// the named stamp in check:intent (AC2, AC7 first half).
import { describe, it } from 'node:test';
import { each, expect } from './expect.mjs';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { checkChange, parseGate, parseAuto, parseMetadata } from './intent-check-lib.mjs';
import { parseMaintainers, hashEmail } from './maintainers-lib.mjs';
import { metadataProblems, gateShares } from './scan-lib.mjs';

const { people } = parseMaintainers(`maintainers:\n  - ada  ${hashEmail('a@x.org')}  desk,laptop\n`);

describe('parseGate, the four forms', () => {
  it('reads each form with the right by/who', () => {
    expect(parseGate('2026-12-19')).toEqual({ state: 'recorded', date: '2026-12-19', by: 'owner' });
    expect(parseGate('2026-12-19 by-agent')).toEqual({ state: 'recorded', date: '2026-12-19', by: 'agent' });
    expect(parseGate('2026-12-19T10:42Z ada@desk', people)).toEqual({ state: 'recorded', date: '2026-12-19', time: '10:42', by: 'owner', who: 'ada@desk' });
    expect(parseGate('2026-12-19T10:42Z by-agent ada@laptop', people)).toEqual({ state: 'recorded', date: '2026-12-19', time: '10:42', by: 'agent', who: 'ada@laptop' });
  });
  each([
    '2026-12-19T10:42 ada@desk',
    '2026-12-19T10:42:07Z ada@desk',
    '2026-12-19T10:42Z by-agent',
    '2026-12-19T10:42Z',
    '2026-12-19T25:00Z ada@desk',
    '2026-12-19T10:60Z ada@desk',
    '2026-12-19T10:42+02:00 ada@desk',
    '2026-12-19 ada@desk',
    '2026-12-19 by-agent ada@desk',
  ])('rejects %s', (v) => {
    expect(parseGate(v, people).state).toBe('malformed');
  });
  it('rejects a person or computer that is not in the list, but only when a list is given', () => {
    const unlisted = parseGate('2026-12-19T10:42Z ada@nas', people);
    expect(unlisted.state).toBe('malformed');
    expect(unlisted.reason).toContain('ada@nas');
    expect(parseGate('2026-12-19T10:42Z bob@desk', people).state).toBe('malformed');
    expect(parseGate('2026-12-19T10:42Z by-agent bob@desk', people).state).toBe('malformed');
    expect(parseGate('2026-12-19T10:42Z bob@desk').state).toBe('recorded');
  });
  it('auto_authorized reads the same forms', () => {
    expect(parseAuto({ auto_authorized: '2026-12-19T10:42Z by-agent ada@desk' }, people).authorized.who).toBe('ada@desk');
    expect(parseAuto({ auto_authorized: '2026-12-19T10:42Z by-agent bob@desk' }, people).authorized.state).toBe('malformed');
  });
});

const meta = (over = {}) => ({
  id: '27', type: 'fix', status: 'in-progress',
  intent_accepted: '2026-12-19T10:42Z ada@desk', plan_approved: '2026-12-19T10:43Z by-agent ada@laptop', ...over,
});
const input = (m, maintainers = people) => ({
  branch: 'fix/27-x', metadata: m, intentDir: 'intents/27-x', intentFiles: ['intent.md', 'plan.md', 'metadata.yml'],
  diff: [{ path: 'src/engine/a.ts', added: 1, deleted: 0 }, { path: 'src/engine/a.test.ts', added: 1, deleted: 0 }],
  maintainers,
});

describe('checkChange with the list', () => {
  it('passes named gates, fails an unknown person naming the field', () => {
    expect(checkChange(input(meta())).errors).toEqual([]);
    const r = checkChange(input(meta({ plan_approved: '2026-12-19T10:43Z bob@desk' })));
    expect(r.errors.join('\n')).toMatch(/plan_approved .*bob@desk is not in maintainers\.yml/);
  });
  it('fails an unknown auto_authorized person', () => {
    expect(checkChange(input(meta({ auto_authorized: '2026-12-19T10:43Z by-agent bob@desk' }))).errors.join()).toMatch(/auto_authorized/);
  });
  it('fails a malformed holder and delivered, passes them empty or well-formed', () => {
    expect(checkChange(input(meta({ holder: [], delivered: [] }))).errors).toEqual([]);
    expect(checkChange(input(meta({ holder: 'ada@laptop', delivered: '2026-12-19T11:00Z ada@desk' }))).errors).toEqual([]);
    expect(checkChange(input(meta({ holder: 'ada' }))).errors.join()).toMatch(/holder/);
    expect(checkChange(input(meta({ holder: 'ada@nas' }))).errors.join()).toMatch(/holder.*not in maintainers/);
    expect(checkChange(input(meta({ delivered: '2026-12-19' }))).errors.join()).toMatch(/delivered/);
    expect(checkChange(input(meta({ delivered: '2026-12-19T11:00Z by-agent ada@desk' }))).errors.join()).toMatch(/delivered/);
  });
});

describe('scan', () => {
  it('flags holder and delivered, and counts a self stamp as owner', () => {
    const intents = [{ id: '1', merged: null, gates: { plan_approved: '2026-12-19T10:42Z ada@desk', intent_accepted: '2026-12-19T10:42Z by-agent ada@desk' }, holder: 'x', delivered: '2026-12-19' }];
    expect(metadataProblems(intents, () => true, people).map((p) => p.field).sort()).toEqual(['delivered', 'holder']);
    const s = gateShares(intents);
    expect(s.plan_approved).toEqual({ owner: 1, agent: 0 });
    expect(s.intent_accepted).toEqual({ owner: 0, agent: 1 });
  });
});

describe('existing metadata still passes', () => {
  const dirs = readdirSync('intents').filter((d) => /^\d+-/.test(d));
  // Real records name real computers, so parse them against the repository's list, not the fixture.
  const realPeople = parseMaintainers(readFileSync('maintainers.yml', 'utf8')).people;
  it('a made-up computer or a time without Z is still malformed against the real list', () => {
    expect(parseGate('2026-12-21T13:55Z by-agent ada@nowhere', realPeople).state).toBe('malformed');
    expect(parseGate('2026-12-21T13:55 by-agent ada@new-laptop', realPeople).state).toBe('malformed');
  });
  it('every intents/*/metadata.yml gate and auto_authorized stays well-formed', () => {
    for (const d of dirs) {
      let text;
      try { text = readFileSync(join('intents', d, 'metadata.yml'), 'utf8'); } catch { continue; }
      const m = parseMetadata(text);
      for (const f of ['intent_accepted', 'spec_accepted', 'plan_approved', 'live_checked', 'auto_authorized']) {
        expect(parseGate(m[f], realPeople).state, `${d} ${f}`).not.toBe('malformed');
      }
    }
  });
});

describe('checkChange with every gate and auto_authorized named', () => {
  const list = [{ handle: 'ada', hash: `sha256:${'a'.repeat(64)}`, computers: ['desk', 'laptop'] }];
  const named = {
    id: '110',
    slug: 'two-people',
    type: 'feature',
    status: 'in-review',
    intent_accepted: '2026-12-19T10:00Z by-agent ada@laptop',
    spec_accepted: '2026-12-19T10:05Z ada@desk',
    plan_approved: '2026-12-19T10:10Z by-agent ada@laptop',
    live_checked: '2026-12-19T10:15Z ada@laptop',
    auto_authorized: '2026-12-19T10:00Z by-agent ada@laptop',
    holder: 'ada@laptop',
    delivered: '2026-12-19T11:00Z ada@laptop',
  };
  const check = (metadata) =>
    checkChange({
      branch: 'feat/110-two-people',
      metadata,
      intentDir: 'intents/110-two-people',
      intentFiles: ['intent.md', 'spec.md', 'plan.md', 'metadata.yml'],
      diff: [{ path: 'scripts/maintainers-lib.mjs', added: 10, deleted: 0 }, { path: 'scripts/maintainers-lib.test.mjs', added: 10, deleted: 0 }],
      maintainers: list,
    });
  it('has no errors and no routes', () => {
    const result = check(named);
    expect(result.errors).toEqual([]);
    expect(result.routes).toEqual([]);
  });
  it('fails on a computer the list does not know', () => {
    expect(check({ ...named, plan_approved: '2026-12-19T10:10Z ada@nas' }).errors.join()).toMatch(/plan_approved/);
  });
});
