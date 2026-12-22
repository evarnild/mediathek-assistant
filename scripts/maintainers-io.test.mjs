import { afterEach, beforeEach, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { whoami, hashLine, readMaintainersText } from './maintainers-io.mjs';
import { hashEmail } from './maintainers-lib.mjs';

let dir;
const git = (...a) => execFileSync('git', a, { cwd: dir, encoding: 'utf8' });
beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), 'whoami-'));
  git('init', '-q');
  git('config', 'user.email', 'me@example.org');
  writeFileSync(join(dir, 'maintainers.yml'), `maintainers:\n  - ada  ${hashEmail('me@example.org')}  desk,laptop\n`);
});
afterEach(() => rmSync(dir, { recursive: true, force: true }));

describe('whoami (throwaway repo)', () => {
  it('fails with no computer setting, then resolves once set', () => {
    expect(whoami(dir)).toMatchObject({ ok: false });
    git('config', 'mediathek-assistant.computer', 'laptop');
    expect(whoami(dir)).toMatchObject({ ok: true, who: 'ada@laptop' });
  });
  it('hashLine never carries the address', () => {
    expect(hashLine(dir)).toContain(hashEmail('me@example.org'));
    expect(hashLine(dir)).not.toContain('example.org');
  });
  it('reads the list from a ref, and an absent file is empty', () => {
    git('add', '.');
    git('-c', 'user.name=t', 'commit', '-qm', 'x');
    expect(readMaintainersText(dir, 'HEAD')).toContain('ada');
    expect(readMaintainersText(dir, 'nope')).toBe('');
  });
});
