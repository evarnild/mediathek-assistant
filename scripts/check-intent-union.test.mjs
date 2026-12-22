// check:intent checks a stamp against the UNION of main's maintainers.yml
// and the checked tree's, in a throwaway repository (never this one).
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { after as afterAll, before as beforeAll, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { hashEmail } from './maintainers-lib.mjs';

const CHECK = join(dirname(fileURLToPath(import.meta.url)), 'check-intent.mjs');
const GIT_ENV = {
  ...Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/i.test(k))),
  GIT_AUTHOR_NAME: 't',
  GIT_AUTHOR_EMAIL: 't@example.com',
  GIT_COMMITTER_NAME: 't',
  GIT_COMMITTER_EMAIL: 't@example.com',
};
const list = (handle, computers) => `maintainers:\n  - ${handle}  ${hashEmail(`${handle}@example.com`)}  ${computers}\n`;
let sandbox;
let repo;
const git = (...args) => execFileSync('git', args, { cwd: repo, env: GIT_ENV, encoding: 'utf8' }).trim();
const check = (...args) => spawnSync(process.execPath, [CHECK, ...args], { cwd: repo, env: GIT_ENV, encoding: 'utf8' });
const metadata = (accepted, approved) =>
  `id: 96\nslug: probe\ntype: fix\nstatus: in-progress\nintent_accepted: ${accepted}\nplan_approved: ${approved}\n`;

function branchWith(name, id, accepted, approved) {
  git('checkout', '-q', 'main');
  git('checkout', '-q', '-b', name);
  // the branch's own list names bob@laptop and no longer lists alice
  writeFileSync(join(repo, 'maintainers.yml'), list('bob', 'laptop'));
  const dir = join(repo, 'intents', `${id}-probe`);
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'intent.md'), '# probe\n');
  writeFileSync(join(dir, 'plan.md'), '# plan\n');
  writeFileSync(join(dir, 'metadata.yml'), metadata(accepted, approved).replace('id: 96', `id: ${id}`));
  mkdirSync(join(repo, 'src'), { recursive: true });
  writeFileSync(join(repo, 'src', 'probe.test.ts'), '// t\n');
  git('add', '.');
  git('commit', '-q', '-m', 'probe');
  git('checkout', '-q', 'main');
}

beforeAll(() => {
  sandbox = mkdtempSync(join(tmpdir(), 'h110-union-'));
  repo = join(sandbox, 'repo');
  mkdirSync(repo);
  git('init', '-q', '-b', 'main');
  git('config', 'core.autocrlf', 'false');
  writeFileSync(join(repo, 'maintainers.yml'), list('alice', 'desk'));
  writeFileSync(join(repo, 'README.md'), 'probe\n');
  git('add', '.');
  git('commit', '-q', '-m', 'init');
  // alice@desk exists only on main; bob@laptop only on the branch
  branchWith('fix/96-probe', 96, '2026-12-19T10:42Z alice@desk', '2026-12-19T10:43Z by-agent bob@laptop');
  branchWith('fix/95-probe', 95, '2026-12-19T10:42Z alice@desk', '2026-12-19T10:43Z by-agent carol@laptop');
});
afterAll(() => rmSync(sandbox, { recursive: true, force: true }));

describe('check:intent checks a stamp against main\'s list united with the branch\'s', { timeout: 60_000 }, () => {
  it('accepts a person only main lists and a person only the branch lists, in branch mode', () => {
    const r = check('fix/96-probe');
    expect(r.stdout + r.stderr).not.toMatch(/not in maintainers\.yml/);
    expect(r.status, r.stdout + r.stderr).toBe(0);
  });

  it('does the same in working-tree mode', () => {
    git('checkout', '-q', 'fix/96-probe');
    try {
      const r = check();
      expect(r.stdout + r.stderr).not.toMatch(/not in maintainers\.yml/);
      expect(r.status, r.stdout + r.stderr).toBe(0);
    } finally {
      git('checkout', '-q', 'main');
    }
  });

  it('still fails a person neither list has', () => {
    const r = check('fix/95-probe');
    expect(r.status).toBe(1);
    expect(r.stdout).toMatch(/carol@laptop is not in maintainers\.yml/);
  });
});
