#!/usr/bin/env node
// `npm run spawn -- <id> [--base <ref>] [--no-install]`
// `npm run spawn -- <id> --remove [--unmerged]`
//
// Turns intent <id> into a ready parallel session: a worktree on the intent's
// branch in ../mediathek-assistant-wt/<id>-<slug>, the project's own per-worktree setup
// (`npm run setup:worktree` if package.json defines it: installing
// dependencies, say; §1 picks the stack, so the kit defines none), a reserved
// dev port, and a CLAUDE.local.md brief the session loads on start.
// `--no-install` skips the setup. `--remove` takes the worktree down once the
// branch is merged; the branch itself is left for the owner to delete.
import { spawnSync } from 'node:child_process';
import { appendFileSync, cpSync, existsSync, lstatSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { appendEvent, git, mainCheckout, readBlockers, readIntentMetadata, readIntentMetadataFromBranch } from './session-io.mjs';
import { branchFor, parseWorktreeList, pathKey, portFor, sessionBrief, worktreePathFor } from './session-lib.mjs';
import { parseBranch } from './intent-check-lib.mjs';
import { commitHolder, mainIntent } from './holder-io.mjs';
import { bringToOrigin, describeBranch, fetchOrigin, hasOrigin, intentRefs, runPushBranch, verdictHere } from './branch-copy-io.mjs';
import { whoami } from './maintainers-io.mjs';

const args = process.argv.slice(2);
const flag = (name) => args.includes(name);
const option = (name, fallback) => (args.includes(name) ? args[args.indexOf(name) + 1] : fallback);
const id = args.find((a, i) => /^\d+$/.test(a) && args[i - 1] !== '--base');

function fail(message) {
  console.error(`spawn: ${message}`);
  process.exit(1);
}

function branchExists(root, branch) {
  try {
    git(root, 'show-ref', '--verify', '--quiet', `refs/heads/${branch}`);
    return true;
  } catch {
    return false;
  }
}

/**
 * An intent drafted in the main checkout but never committed would stay
 * behind as untracked files and block the merge back. Move it with its branch.
 */
function carryIntentFolder(root, dir, path) {
  if (!existsSync(join(root, dir))) return; // read from its branch: nothing in the main checkout to carry
  const tracked = git(root, 'ls-files', '--', dir);
  if (tracked) {
    if (git(root, 'status', '--porcelain', '--', dir)) {
      console.warn(`spawn: ${dir} has uncommitted changes in the main checkout; they are NOT in the worktree.`);
    }
    return;
  }
  if (existsSync(join(path, dir))) {
    console.warn(`spawn: ${dir} exists both on the branch and untracked in the main checkout; left both alone.`);
    return;
  }
  cpSync(join(root, dir), join(path, dir), { recursive: true });
  rmSync(join(root, dir), { recursive: true });
  console.log(`Moved the uncommitted ${dir}/ from the main checkout into the worktree; it travels with the branch.`);
}

/**
 * The brief must never be committed. `.gitignore` may cover it, but a
 * worktree based on a ref without that line would not, so list it in the
 * repository's shared info/exclude.
 */
function ignoreBrief(path) {
  const exclude = resolve(path, git(path, 'rev-parse', '--git-path', 'info/exclude'));
  const current = existsSync(exclude) ? readFileSync(exclude, 'utf8') : '';
  if (/^\/?CLAUDE\.local\.md\s*$/m.test(current)) return;
  mkdirSync(dirname(exclude), { recursive: true });
  appendFileSync(exclude, `${current && !current.endsWith('\n') ? '\n' : ''}CLAUDE.local.md\n`);
}

/** The setup command spawn runs in a new worktree; a no-op when package.json does not define the script. */
const SETUP_COMMAND = 'npm run setup:worktree --if-present';

/**
 * Runs the project's per-worktree setup. A failure warns and does not fail
 * the spawn: the worktree and brief are already there, and the session can
 * run the setup itself.
 */
function setup(path) {
  console.log(`Setting up the worktree (${SETUP_COMMAND})…`);
  // One command string: npm is npm.cmd on Windows, so it needs a shell, and
  // Node deprecates passing an args array alongside shell: true.
  const r = spawnSync(SETUP_COMMAND, { cwd: path, stdio: 'inherit', shell: true });
  if (r.status !== 0) console.warn(`spawn: \`${SETUP_COMMAND}\` failed; run the setup in the worktree before \`npm run verify\`.`);
}

/**
 * Top-level entries of a worktree that are symbolic links or junctions (a
 * shared dependency folder, say). Removing the worktree could delete what
 * they point at, so --remove refuses while there is one.
 */
function linksIn(path) {
  if (!existsSync(path)) return [];
  return readdirSync(path)
    .map((name) => join(path, name))
    .filter((p) => {
      try {
        return lstatSync(p).isSymbolicLink();
      } catch {
        return false;
      }
    });
}

/** The worktree already serving intent `id`, other than the main checkout, or undefined. */
function worktreeFor(root, id) {
  return parseWorktreeList(git(root, 'worktree', 'list', '--porcelain')).find(
    (w) => w.branch && parseBranch(w.branch)?.id === id && pathKey(w.path) !== pathKey(root),
  );
}

/** Refuses (before anything is created) while a direct blocker is open or the blocked_by record is broken. */
function refuseIfBlocked(root, metadata) {
  const { blockers, problems } = readBlockers(root, id, metadata);
  const open = blockers.filter((b) => b.state === 'open').sort((a, b) => Number(a.id) - Number(b.id))[0];
  if (open) fail(`§${id} is blocked by §${open.id} (${open.reason || 'no reason given'}), not merged into main. Ship §${open.id} first.`);
  const unknown = blockers.filter((b) => b.state === 'unknown').sort((a, b) => Number(a.id) - Number(b.id))[0];
  if (unknown) fail(`§${id} has a broken blocked_by record: §${unknown.id} is on no branch. Fix blocked_by in its metadata.yml.`);
  if (problems.length) fail(`§${id} has a broken blocked_by record: ${problems[0]}`);
}

/**
 * Refuses (before anything is created) an intent
 * another <handle>@<computer> holds, as this computer sees it (the branch on
 * origin included, so a handover made on the other computer counts). An empty
 * holder is taken by this clone with a commit on main first, so the branch
 * inherits it. An intent main has no folder for (drafted on a branch only,
 * or pushed from elsewhere) has no main copy to hold: warned, skipped.
 */
function claimHolder(root, seen, branch) {
  const intent = mainIntent(root, id);
  if (!intent && !seen) return console.warn(`spawn: main has no intents/${id}-*/ folder, so the holder is not recorded. Commit the intent on main first.`);
  const me = whoami(root);
  if (!me.ok) fail(me.error);
  const verdict = verdictHere(root, id, seen, me.who);
  if (verdict.state === 'other') fail(verdict.message);
  if (seen?.pick?.note === 'diverged') {
    fail(`${branch} and origin/${branch} have diverged; nothing was created or changed. Look: git log ${branch}..origin/${branch} and git log origin/${branch}..${branch}; decide which to keep (nothing is forced).`);
  }
  if (verdict.state !== 'free') return;
  if (!intent) return console.warn(`spawn: main has no intents/${id}-*/ folder, so the holder is not recorded. Commit the intent on main first.`);
  const trailers = args.flatMap((a, i) => (args[i - 1] === '--trailer' ? [a] : []));
  const done = commitHolder(root, id, intent, me.who, trailers);
  if (done.ok) console.log(`§${id} is now held by ${me.who} (${done.hash} on main, not pushed).`);
  else console.warn(`spawn: the holder was not recorded: ${done.why}.`);
}

/** once the worktree exists, push the branch (a failure is reported; the worktree is kept). */
function pushBranch(root) {
  if (!hasOrigin(root)) return;
  const r = runPushBranch(root, id);
  const text = `${r.stdout}${r.stderr}`.trim();
  if (r.status === 0) console.log(text);
  else console.warn(`spawn: the branch was not pushed (the worktree is kept). ${text}`);
}

function spawn() {
  const root = mainCheckout(process.cwd());
  const existing = worktreeFor(root, id);
  if (existing) fail(`§${id} already has a worktree at ${existing.path} (${existing.branch}). See npm run sessions.`);
  // Fetch first (a failure is a warning); origin's copy may be the only one here.
  const fetched = fetchOrigin(root);
  if (fetched.line) console.warn(`spawn: ${fetched.line}`);
  const me = whoami(root);
  const seen = describeBranch(root, id, intentRefs(root).get(id), { me: me.ok ? me.who : null });
  const found = readIntentMetadata(root, id) ?? readIntentMetadataFromBranch(root, id) ?? (seen && !seen.conflict && seen.metadata ? { dir: seen.dir, metadata: seen.metadata } : null);
  if (!found) fail(`no intents/${id}-*/metadata.yml in ${root} or on any local branch for §${id}. Draft it with /intent first.`);
  const { dir, metadata } = found;
  refuseIfBlocked(root, metadata);
  const path = worktreePathFor(root, id, metadata.slug);
  if (existsSync(path)) fail(`${path} already exists. See npm run sessions.`);
  const branch = branchFor({ type: metadata.type, id, slug: metadata.slug });
  claimHolder(root, seen && !seen.conflict ? seen : null, branch);
  const moved = bringToOrigin(root, branch);
  if (moved.state === 'dirty') fail(`${branch} is checked out at ${moved.path} with uncommitted changes, so it cannot be brought to origin/${branch}. Commit or stash there first.`);
  const port = portFor(id);

  if (branchExists(root, branch)) git(root, 'worktree', 'add', path, branch);
  else git(root, 'worktree', 'add', '-b', branch, path, option('--base', 'main'));
  pushBranch(root);
  carryIntentFolder(root, dir, path);
  ignoreBrief(path);
  writeFileSync(
    join(path, 'CLAUDE.local.md'),
    sessionBrief({ id, slug: metadata.slug, type: metadata.type, branch, intentDir: dir, port, coordinatorPath: root }),
  );
  if (!flag('--no-install')) setup(path);
  appendEvent(path, { event: 'spawned', detail: `port ${port}` });

  console.log(`
§${id} ready
  worktree  ${path}
  branch    ${branch}
  port      ${port}   (reserved for a dev server, if the project runs one)
  status    ${metadata.status}

Start its session:  cd "${path}" && claude
(or open that folder in the Claude Code desktop app)`);
}

function remove() {
  const root = mainCheckout(process.cwd());
  const wt = worktreeFor(root, id);
  if (!wt) fail(`no worktree for §${id}. See npm run sessions.`);
  const links = linksIn(wt.path);
  if (links.length) {
    const how = process.platform === 'win32' ? 'cmd //c rmdir "<path>"' : 'rm "<path>"';
    fail(`${links.join(', ')} ${links.length > 1 ? 'are links' : 'is a link'}. Removing the worktree could wipe the target. Delete the link first (${how}), then re-run.`);
  }
  try {
    git(root, 'merge-base', '--is-ancestor', wt.branch, 'main');
  } catch {
    if (!flag('--unmerged')) fail(`${wt.branch} is not merged into main. Pass --unmerged to remove the worktree anyway (the branch is kept).`);
  }
  git(root, 'worktree', 'remove', wt.path);
  appendEvent(root, { event: 'removed', id, branch: wt.branch, worktree: wt.path });
  console.log(`Removed ${wt.path}. Branch ${wt.branch} is kept; delete it with: git branch -d ${wt.branch}`);
}

if (!id) fail('usage: npm run spawn -- <id> [--base <ref>] [--no-install] | <id> --remove [--unmerged]');
try {
  if (flag('--remove')) remove();
  else spawn();
} catch (e) {
  fail(e.stderr?.toString().trim() || e.message);
}
