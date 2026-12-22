// The git/fs half of "who is who": reads one checkout's git config and
// the committed maintainers.yml. The rules live in maintainers-lib.mjs.
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseMaintainers, resolvePerson, hashEmail } from './maintainers-lib.mjs';

/** One git config value, or '' when unset. */
function config(cwd, key) {
  try {
    return execFileSync('git', ['config', '--get', key], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return '';
  }
}

/** maintainers.yml text from a ref (git show) or, with no ref, the working tree; '' when absent. */
export function readMaintainersText(cwd, ref = null) {
  if (ref) {
    try {
      return execFileSync('git', ['show', `${ref}:maintainers.yml`], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
    } catch {
      return '';
    }
  }
  const p = join(cwd, 'maintainers.yml');
  return existsSync(p) ? readFileSync(p, 'utf8') : '';
}

/**
 * This clone's person, from `git config user.email`, `mediathek-assistant.computer`
 * (shared by every worktree of the clone) and the list in `cwd`'s checkout.
 * Never falls back: a failure carries the message to print.
 */
export function whoami(cwd) {
  const { people } = parseMaintainers(readMaintainersText(cwd));
  return resolvePerson({ email: config(cwd, 'user.email'), computer: config(cwd, 'mediathek-assistant.computer'), people });
}

/** The line to add to maintainers.yml for this clone (the email is hashed, never printed). */
export function hashLine(cwd) {
  const email = config(cwd, 'user.email');
  if (!email) return null;
  const computer = config(cwd, 'mediathek-assistant.computer') || '<computer>';
  return `  - <handle>    ${hashEmail(email)}    ${computer}`;
}
