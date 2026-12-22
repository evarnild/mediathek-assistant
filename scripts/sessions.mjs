#!/usr/bin/env node
// `npm run sessions [-- --log [N]]`
//
// The coordinator's view of parallel work: every worktree with its
// intent status and gates (read live from that worktree's metadata.yml),
// commits ahead/behind main, uncommitted files, and what its Claude Code
// session last did (from the hook-written event log). Sessions waiting on
// the owner sort first. `--log` tails the event log instead; `--json` prints
// the rows as data. The "Waiting on you" section is the inbox
// (`npm run inbox`); `--json` stays the rows.
import { existsSync } from 'node:fs';
import { eventLogPath, git, mainCheckout, readEvents, readIntentMetadata } from './session-io.mjs';
import {
  formatEvent,
  formatStatusTable,
  latestEventByWorktree,
  metadataColumns,
  parseWorktreeList,
  pathKey,
  portFor,
  sessionState,
  sessionsData,
} from './session-lib.mjs';
import { parseBranch } from './intent-check-lib.mjs';
import { describeBranch, elsewhereRows, fetchOrigin, intentRefs, mainIsBehindOrigin } from './branch-copy-io.mjs';
import { pushedColumn } from './branch-copy-lib.mjs';
import { whoami } from './maintainers-io.mjs';
import { loadInbox } from './inbox-io.mjs';
import { waitingSection } from './inbox-lib.mjs';

const args = process.argv.slice(2);
const root = mainCheckout(process.cwd());
const logFile = eventLogPath(root);
const events = readEvents(root);

// fetch first (the failure line goes to stderr); --no-fetch skips it.
const fetched = fetchOrigin(root, { noFetch: args.includes('--no-fetch') });
if (fetched.line) console.error(fetched.line);
const who = whoami(root);
const me = who.ok ? who.who : null;
const refs = intentRefs(root);
const mainBehindOrigin = mainIsBehindOrigin(root);

function aheadBehind(branch) {
  if (!branch || branch === 'main') return { ahead: null, behind: null };
  const [behind, ahead] = git(root, 'rev-list', '--left-right', '--count', `main...${branch}`).split(/\s+/).map(Number);
  return { ahead, behind };
}

function dirtyCount(path) {
  try {
    return git(path, 'status', '--porcelain').split('\n').filter(Boolean).length;
  } catch {
    return null; // prunable: the directory is gone
  }
}

function rowFor(wt, latest) {
  const parsed = wt.branch ? parseBranch(wt.branch) : null;
  const intent = parsed && existsSync(wt.path) ? readIntentMetadata(wt.path, parsed.id) : null;
  const seen = parsed ? describeBranch(root, parsed.id, refs.get(parsed.id), { me, mainBehindOrigin }) : null;
  return {
    kind: 'worktree',
    pushed: seen && !seen.conflict ? pushedColumn(seen.remote) : null,
    holder: seen?.holder ?? null,
    staleDays: seen?.staleDays ?? null,
    id: parsed?.id ?? null,
    branch: wt.branch,
    path: wt.path,
    ...metadataColumns(intent?.metadata),
    ...aheadBehind(wt.branch),
    dirty: dirtyCount(wt.path),
    port: parsed ? portFor(parsed.id) : null,
    session: sessionState(latest.get(pathKey(wt.path))),
  };
}

function printTable(rows) {
  console.log(formatStatusTable(rows, Date.now()));
  const behind = rows.filter((r) => r.id && r.behind > 0 && r.session.state !== 'closed');
  if (behind.length) {
    console.log(`
Behind main (rebase before review): ${behind.map((r) => `§${r.id} (-${r.behind})`).join(', ')}`);
  }
  const ready = rows.filter((r) => r.status === 'in-review');
  if (ready.length) console.log(`Ready for /review: ${ready.map((r) => `§${r.id} ${r.branch}`).join(', ')}`);
  // What waits on the owner, from the same library as `npm run inbox`.
  const waiting = waitingSection(loadInbox(root));
  if (waiting) console.log(`\n${waiting}`);
  console.log(`
Event log: ${logFile}`);
}

if (args.includes('--log')) {
  const n = Number(args[args.indexOf('--log') + 1]) || 20;
  console.log(events.slice(-n).map(formatEvent).join('\n') || '(no events yet)');
} else {
  const latest = latestEventByWorktree(events);
  const rows = parseWorktreeList(git(root, 'worktree', 'list', '--porcelain')).map((wt) => rowFor(wt, latest));
  const worktreeIds = new Set(rows.filter((r) => r.id).map((r) => r.id));
  rows.push(...elsewhereRows(root, refs, { worktreeIds, me, mainBehindOrigin }));
  if (args.includes('--json')) {
    console.log(JSON.stringify(sessionsData(rows, Date.now()), null, 2));
  } else {
    printTable(rows);
  }
}
