// Test helper: a bare "origin" and two clones of it in the OS temp
// dir, standing in for two computers. Never the real repository or a network.
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { hashEmail } from '../maintainers-lib.mjs';

const here = dirname(fileURLToPath(import.meta.url));
export const SCRIPTS = join(here, '..');

// No inherited GIT_* variable may point the sandbox's git at the real repository.
export const GIT_ENV = {
  ...Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/i.test(k))),
  GIT_AUTHOR_NAME: 't',
  GIT_AUTHOR_EMAIL: 't@example.com',
  GIT_COMMITTER_NAME: 't',
  GIT_COMMITTER_EMAIL: 't@example.com',
};
// A sandbox git never runs outside the OS temp dir: an undefined or stray cwd would be this repository.
export const inTemp = (cwd) => {
  if (typeof cwd !== 'string') return false;
  const dir = resolve(cwd).toLowerCase();
  const tmp = resolve(tmpdir()).toLowerCase();
  return dir === tmp || dir.startsWith(tmp.endsWith(sep) ? tmp : tmp + sep); // the separator: a sibling `<tmp>2` is not inside
};
export const assertInTemp = (cwd) => {
  if (!inTemp(cwd)) throw new Error(`test git refused to run outside the temp dir (cwd: ${String(cwd)})`);
};
export const git = (cwd, ...args) => gitWith(cwd, {}, ...args);
/** `git` with extra environment variables (e.g. a commit date), still only inside the temp dir. */
export const gitWith = (cwd, env, ...args) => {
  assertInTemp(cwd);
  return execFileSync('git', args, { cwd, env: { ...GIT_ENV, ...env }, encoding: 'utf8' }).trim();
};
export const gitTry = (cwd, ...args) => {
  try {
    return git(cwd, ...args);
  } catch {
    return null;
  }
};
/** Runs scripts/<name> in `cwd` with the sandbox environment. */
export const run = (cwd, script, args = [], env = {}) => {
  if (!inTemp(cwd)) throw new Error(`test run refused outside the temp dir (cwd: ${String(cwd)})`);
  return spawnSync(process.execPath, [join(SCRIPTS, script), ...args], { cwd, env: { ...GIT_ENV, ...env }, encoding: 'utf8', timeout: 120_000 });
};

/** Metadata text of a test intent. */
export const meta = (id, { holder = '', status = 'draft', type = 'fix' } = {}) =>
  `id: ${id}\nslug: s${id}\n${holder ? `holder: ${holder}\n` : ''}type: ${type}\nstatus: ${status}\ntitle: t\nintent_accepted:\nplan_approved:\n`;

/** Commits intent `id`'s folder on main of `repo` (not pushed). */
export function commitIntent(repo, id, opts = {}) {
  const dir = join(repo, 'intents', `${id}-s${id}`);
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, 'metadata.yml'), meta(id, opts));
  writeFileSync(join(dir, 'intent.md'), `# ${id}\n`);
  git(repo, 'add', '.');
  git(repo, 'commit', '-q', '-m', `intent ${id}`);
}

/**
 * `{ sandbox, origin, a, b, cleanup }`: clone `a` is ada@old-laptop, clone
 * `b` is ada@new-laptop (one fake email, as the owner's two computers). Each
 * lives in its own folder so their sibling `mediathek-assistant-wt/` never collide.
 * main (with maintainers.yml) is pushed to origin once, before cloning b.
 */
export function makeTwoClones(prefix = 'h112-') {
  const sandbox = mkdtempSync(join(tmpdir(), prefix));
  const origin = join(sandbox, 'origin.git');
  mkdirSync(origin);
  git(origin, 'init', '-q', '--bare', '-b', 'main');
  const a = join(sandbox, 'a', 'repo');
  const b = join(sandbox, 'b', 'repo');
  mkdirSync(a, { recursive: true });
  git(a, 'init', '-q', '-b', 'main');
  setup(a, 'old-laptop');
  git(a, 'remote', 'add', 'origin', origin);
  writeFileSync(join(a, 'maintainers.yml'), `maintainers:\n  - ada  ${hashEmail('t@example.com')}  old-laptop,new-laptop\n`);
  writeFileSync(join(a, 'README.md'), 'probe\n');
  git(a, 'add', '.');
  git(a, 'commit', '-q', '-m', 'init');
  git(a, 'push', '-q', 'origin', 'main');
  mkdirSync(join(sandbox, 'b'), { recursive: true });
  git(sandbox, 'clone', '-q', origin, b);
  setup(b, 'new-laptop');
  const cleanup = () => {
    for (const repo of [a, b]) {
      try {
        const paths = git(repo, 'worktree', 'list', '--porcelain').split(/\r?\n/).filter((l) => l.startsWith('worktree ')).map((l) => l.slice(9)).slice(1);
        for (const p of paths) git(repo, 'worktree', 'remove', '--force', p);
      } catch {
        // the sandbox goes anyway
      }
    }
    rmSync(sandbox, { recursive: true, force: true });
  };
  return { sandbox, origin, a, b, cleanup };
}

function setup(repo, computer) {
  git(repo, 'config', 'core.autocrlf', 'false');
  git(repo, 'config', 'user.email', 't@example.com');
  git(repo, 'config', 'mediathek-assistant.computer', computer);
}
