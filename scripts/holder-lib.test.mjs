import { describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { holderVerdict, setHolder } from './holder-lib.mjs';

describe('holderVerdict', () => {
  it('an empty holder is free (empty value parses as [])', () => {
    expect(holderVerdict({ id: '27', holder: [], me: 'ada@desk' }).state).toBe('free');
    expect(holderVerdict({ id: '27', holder: undefined, me: 'ada@desk' }).state).toBe('free');
  });
  it('my own holder is mine', () => {
    expect(holderVerdict({ id: '27', holder: 'ada@desk', me: 'ada@desk' })).toMatchObject({ state: 'mine', message: null });
  });
  it('another holder is refused, naming who and the handover command', () => {
    const v = holderVerdict({ id: '27', holder: 'ada@laptop', me: 'ada@desk' });
    expect(v.state).toBe('other');
    expect(v.message).toContain('\u00a727 is held by ada@laptop');
    expect(v.message).toContain('npm run hold -- 27');
  });
});

describe('setHolder', () => {
  const text = 'id: 9\r\nslug: x\r\ntype: fix\r\nstatus: draft\r\n';
  it('inserts after slug and changes nothing else (CRLF kept)', () => {
    expect(setHolder(text, 'ada@desk')).toBe('id: 9\r\nslug: x\r\nholder: ada@desk\r\ntype: fix\r\nstatus: draft\r\n');
  });
  it('rewrites only the holder line when present', () => {
    const had = 'id: 9\nslug: x\nholder: ada@laptop\nstatus: draft\n';
    expect(setHolder(had, 'ada@desk')).toBe('id: 9\nslug: x\nholder: ada@desk\nstatus: draft\n');
  });
  it('fills an empty holder: line', () => {
    expect(setHolder('slug: x\nholder:   # c\nstatus: a\n', 'ada@desk')).toBe('slug: x\nholder: ada@desk\nstatus: a\n');
  });
});
