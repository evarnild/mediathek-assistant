// End-to-end tests for the holder against a throwaway repository:
// `npm run spawn` refuses or takes a holder, `npm run hold` rewrites one line,
// and a main-side holder write merges cleanly with a branch's own edits.
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { after as afterAll, before as beforeAll, describe, it } from 'node:test';
import { expect } from './expect.mjs';
import { hashEmail } from './maintainers-lib.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const SPAWN = join(here, 'spawn-intent.mjs');
const HOLD = join(here, 'hold.mjs');
const GIT_ENV = {
  ...Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/i.test(k))),
  GIT_AUTHOR_NAME: 't',
  GIT_AUTHOR_EMAIL: 't@example.com',
  GIT_COMMITTER_NAME: 't',
  GIT_COMMITTER_EMAIL: 't@example.com',
};
let sandbox;
let repo;
const git = (cwd, ...args) => execFileSync('git', args, { cwd, env: GIT_ENV, encoding: 'utf8' }).trim();
const run = (script, args) => spawnSync(process.execPath, [script, ...args], { cwd: repo, env: GIT_ENV, encoding: 'utf8' });
const meta = (id, holder = '') =>
  `id: ${id}\nslug: s${id}\ntype: fix\nstatus: draft\ntitle: t\nintent_accepted:\nplan_approved:\n${holder ? `holder: ${holder}\n` : ''}`;
const commitIntent = (id, holder) => {
  const dir = join(repo, 'intents', `${id}-s${id}`);
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'metadata.yml'), meta(id, holder));
  writeFileSync(join(dir, 'intent.md'), `# ${id}\n`);
  git(repo, 'add', '.');
  git(repo, 'commit', '-q', '-m', `intent ${id}`);
};
const metaOnMain = (id) => git(repo, 'show', `main:intents/${id}-s${id}/metadata.yml`);
const branchExists = (b) => git(repo, 'branch', '--list', b) !== '';

beforeAll(() => {
  sandbox = mkdtempSync(join(tmpdir(), 'h110-holder-'));
  repo = join(sandbox, 'repo');
  mkdirSync(repo);
  git(repo, 'init', '-q', '-b', 'main');
  git(repo, 'config', 'core.autocrlf', 'false');
  git(repo, 'config', 'user.email', 't@example.com');
  git(repo, 'config', 'mediathek-assistant.computer', 'desk');
  writeFileSync(join(repo, 'maintainers.yml'), `maintainers:\n  - tester  ${hashEmail('t@example.com')}  desk,laptop\n`);
  writeFileSync(join(repo, 'README.md'), 'probe\n');
  git(repo, 'add', '.');
  git(repo, 'commit', '-q', '-m', 'init');
});
afterAll(() => {
  try {
    const paths = git(repo, 'worktree', 'list', '--porcelain').split(/\r?\n/).filter((l) => l.startsWith('worktree ')).map((l) => l.slice(9)).slice(1);
    for (const p of paths) git(repo, 'worktree', 'remove', '--force', p);
  } catch {
    // the sandbox goes anyway
  }
  rmSync(sandbox, { recursive: true, force: true });
});

describe('npm run spawn and the holder', { timeout: 60_000 }, () => {
  it('refuses an intent another computer holds, creating no worktree and no branch', () => {
    commitIntent(50, 'tester@laptop');
    const r = run(SPAWN, ['50', '--no-install']);
    expect(r.status).toBe(1);
    expect(r.stderr).toContain('\u00a750 is held by tester@laptop');
    expect(r.stderr).toContain('npm run hold -- 50');
    expect(branchExists('fix/50-s50')).toBe(false);
    expect(existsSync(join(sandbox, 'mediathek-assistant-wt', '50-s50'))).toBe(false);
  });

  it('takes an empty holder with a commit on main before the branch exists', () => {
    commitIntent(51);
    const r = run(SPAWN, ['51', '--no-install']);
    expect(r.status, r.stderr).toBe(0);
    expect(git(repo, 'log', '--format=%s', '-3', 'main').split('\n')).toContain('\u00a751: held by tester@desk');
    expect(metaOnMain(51)).toContain('slug: s51\nholder: tester@desk\ntype: fix');
    // the branch was created after the commit, so it inherits the holder
    expect(git(repo, 'show', 'fix/51-s51:intents/51-s51/metadata.yml')).toContain('holder: tester@desk');
    expect(git(repo, 'merge-base', '--is-ancestor', 'main', 'fix/51-s51') === '').toBe(true);
  });

  it('spawns an intent that I already hold, and one main has no folder for (with a warning)', () => {
    commitIntent(52, 'tester@desk');
    expect(run(SPAWN, ['52', '--no-install']).status).toBe(0);
    const dir = join(repo, 'intents', '53-s53');
    mkdirSync(dir, { recursive: true });
    writeFileSync(join(dir, 'metadata.yml'), meta(53));
    const r = run(SPAWN, ['53', '--no-install']);
    expect(r.status, r.stderr).toBe(0);
    expect(r.stderr).toMatch(/main has no intents\/53-\*\/ folder/);
  });

  it('does not take the holder when the worktree path already exists', () => {
    commitIntent(55);
    mkdirSync(join(sandbox, 'mediathek-assistant-wt', '55-s55'), { recursive: true });
    const head = git(repo, 'rev-parse', 'main');
    const r = run(SPAWN, ['55', '--no-install']);
    expect(r.status).toBe(1);
    expect(r.stderr).toMatch(/already exists/);
    expect(git(repo, 'rev-parse', 'main')).toBe(head);
  });

  it('stops with whoami\'s message, creating nothing, when this clone has no computer name', () => {
    commitIntent(54);
    git(repo, 'config', '--unset', 'mediathek-assistant.computer');
    try {
      const r = run(SPAWN, ['54', '--no-install']);
      expect(r.status).toBe(1);
      expect(r.stderr).toMatch(/no computer name/);
      expect(branchExists('fix/54-s54')).toBe(false);
    } finally {
      git(repo, 'config', 'mediathek-assistant.computer', 'desk');
    }
  });
});

describe('npm run hold', { timeout: 60_000 }, () => {
  it('rewrites only the holder line, commits that file alone, and says main is not pushed', () => {
    commitIntent(60, 'tester@laptop');
    const before = metaOnMain(60);
    const r = run(HOLD, ['60']);
    expect(r.status, r.stderr).toBe(0);
    expect(r.stdout).toMatch(/held by tester@desk/);
    expect(r.stdout).toMatch(/not pushed/);
    expect(r.stdout).toMatch(/once main is pushed/);
    expect(metaOnMain(60)).toBe(before.replace('holder: tester@laptop', 'holder: tester@desk'));
    expect(git(repo, 'log', '-1', '--format=%s', 'main')).toBe('\u00a760: held by tester@desk');
    expect(git(repo, 'show', '--name-only', '--format=', 'main')).toBe('intents/60-s60/metadata.yml');
  });

  it('--check reports mine, free and another, and writes nothing', () => {
    commitIntent(61, 'tester@laptop');
    commitIntent(62);
    const head = git(repo, 'rev-parse', 'main');
    const other = run(HOLD, ['61', '--check']);
    expect(other.status).toBe(1);
    expect(other.stderr + other.stdout).toContain('held by tester@laptop');
    expect(run(HOLD, ['62', '--check']).status).toBe(0);
    expect(run(HOLD, ['60', '--check']).stdout).toMatch(/held by you/);
    expect(git(repo, 'rev-parse', 'main')).toBe(head);
  });

  it('stops with whoami\'s message and leaves main unchanged when this clone has no computer name', () => {
    commitIntent(64, 'tester@laptop');
    const head = git(repo, 'rev-parse', 'main');
    git(repo, 'config', '--unset', 'mediathek-assistant.computer');
    try {
      const r = run(HOLD, ['64']);
      expect(r.status).toBe(1);
      expect(r.stderr).toMatch(/no computer name/);
      expect(git(repo, 'rev-parse', 'main')).toBe(head);
      expect(metaOnMain(64)).toContain('holder: tester@laptop');
    } finally {
      git(repo, 'config', 'mediathek-assistant.computer', 'desk');
    }
  });

  it('--check treats an intent main has no folder for as free, with a warning, and writes nothing', () => {
    const head = git(repo, 'rev-parse', 'main');
    const r = run(HOLD, ['998', '--check']);
    expect(r.status, r.stderr).toBe(0);
    expect(r.stderr + r.stdout).toMatch(/main has no intents\/998-\*\/ folder/);
    expect(r.stdout).toMatch(/free/);
    expect(git(repo, 'rev-parse', 'main')).toBe(head);
  });

  it('refuses when the intent file is dirty, and when main has no folder', () => {
    commitIntent(63, 'tester@laptop');
    const file = join(repo, 'intents', '63-s63', 'metadata.yml');
    writeFileSync(file, `${readFileSync(file, 'utf8')}# edit\n`);
    expect(run(HOLD, ['63']).status).toBe(1);
    git(repo, 'checkout', '--', file);
    expect(run(HOLD, ['999']).stderr).toMatch(/no intents\/999/);
  });
});

describe('a main-side holder write and a branch edit merge cleanly', () => {
  it('holder after slug does not adjoin status or the gates', () => {
    commitIntent(70);
    git(repo, 'branch', 'fix/70-s70');
    git(repo, 'worktree', 'add', '-q', join(sandbox, 'wt70'), 'fix/70-s70');
    const wtDir = join(sandbox, 'wt70');
    const f = join(wtDir, 'intents', '70-s70', 'metadata.yml');
    writeFileSync(f, readFileSync(f, 'utf8').replace('status: draft', 'status: in-progress').replace('intent_accepted:', 'intent_accepted: 2026-12-19T10:42Z tester@desk').replace('plan_approved:', 'plan_approved: 2026-12-19T10:43Z tester@desk'));
    git(wtDir, 'commit', '-qam', 'branch edit');
    expect(run(HOLD, ['70']).status).toBe(0);
    git(repo, 'merge', '--no-ff', '-q', '-m', 'merge', 'fix/70-s70');
    const merged = metaOnMain(70);
    expect(merged).toContain('holder: tester@desk');
    expect(merged).toContain('status: in-progress');
    expect(merged).toContain('plan_approved: 2026-12-19T10:43Z tester@desk');
  });
});
