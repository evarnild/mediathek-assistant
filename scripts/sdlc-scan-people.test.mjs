// `sdlc-scan.mjs` passes the maintainers list to metadataProblems.
// Run in a throwaway repository, never this one.
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { after as afterAll, before as beforeAll, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { hashEmail } from './maintainers-lib.mjs';

const SCAN = join(dirname(fileURLToPath(import.meta.url)), 'sdlc-scan.mjs');
const GIT_ENV = {
  ...Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/i.test(k))),
  GIT_AUTHOR_NAME: 't',
  GIT_AUTHOR_EMAIL: 't@example.com',
  GIT_COMMITTER_NAME: 't',
  GIT_COMMITTER_EMAIL: 't@example.com',
};
let sandbox;
let repo;
const git = (...args) => execFileSync('git', args, { cwd: repo, env: GIT_ENV, encoding: 'utf8' }).trim();

beforeAll(() => {
  sandbox = mkdtempSync(join(tmpdir(), 'h110-scan-'));
  repo = join(sandbox, 'repo');
  mkdirSync(join(repo, 'intents', '7-probe'), { recursive: true });
  git('init', '-q', '-b', 'main');
  git('config', 'core.autocrlf', 'false');
  writeFileSync(join(repo, 'package.json'), '{"scripts":{}}\n');
  writeFileSync(join(repo, 'maintainers.yml'), `maintainers:\n  - ada  ${hashEmail('e@example.com')}  desk\n`);
  writeFileSync(
    join(repo, 'intents', '7-probe', 'metadata.yml'),
    'id: 7\nslug: probe\ntype: fix\nstatus: accepted\nintent_accepted: 2026-12-19T10:42Z bob@desk\nplan_approved: 2026-12-19T10:43Z ada@desk\n',
  );
  git('add', '.');
  git('commit', '-q', '-m', '\u00a77 probe');
});
afterAll(() => rmSync(sandbox, { recursive: true, force: true }));

describe('sdlc-scan --json and the maintainers list', { timeout: 60_000 }, () => {
  it('reports a gate naming a person who is not listed, and only that one', () => {
    const r = spawnSync(process.execPath, [SCAN, '--json'], { cwd: repo, env: GIT_ENV, encoding: 'utf8' });
    expect(r.status, r.stderr).toBe(0);
    const { problems } = JSON.parse(r.stdout);
    expect(problems.map((p) => [String(p.id), p.field])).toEqual([['7', 'intent_accepted']]);
  });
});
