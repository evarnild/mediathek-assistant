#!/usr/bin/env node
// `npm run queue [-- --json | --next-id]`
//
// The intent queue, generated on demand from each intent's
// metadata.yml and git; nothing is written to disk and nobody edits a queue
// by hand. Lists every intent in intents/ on `main`, taking status and gates
// from the intent's branch while that branch exists and is not merged (an
// implementer sets `in-review` there), else from main. `--next-id` prints the
// id `/intent` should take next: one more than the highest §N in
// OVERVIEW.md (main's copy and the working copy), the intents/ of main and of
// every local branch, and the intents/ folders on disk here (a draft /intent
// has not committed yet). The listing shows committed intents only (those on
// main, plus those another computer pushed); it fetches origin first (15 s cap,
// `--no-fetch` skips). `--json` prints the groups as data. The pure half is
// queue-lib.mjs.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { formatQueue, nextId, queueData } from './queue-lib.mjs';
import { queueIo } from './queue-io.mjs';
import { git } from './session-io.mjs';
import { fetchOrigin } from './branch-copy-io.mjs';

const args = process.argv.slice(2);
const root = git(process.cwd(), 'rev-parse', '--show-toplevel');
const MAIN = 'main';
const { tryGit, collectEntries, allIntentIds } = queueIo(root);

// fetch first (not for --next-id), the failure line to stderr so --json stays JSON
if (!args.includes('--next-id')) {
  const fetched = fetchOrigin(root, { noFetch: args.includes('--no-fetch') });
  if (fetched.line) console.error(fetched.line);
}

/** Text of `path` as `main` has it plus the working copy here, so a branch's own edit counts. */
function textOf(path) {
  const onMain = tryGit('show', `${MAIN}:${path}`) ?? '';
  const file = join(root, path);
  return `${onMain}\n${existsSync(file) ? readFileSync(file, 'utf8') : ''}`;
}

if (args.includes('--next-id')) {
  console.log(nextId({ overviewText: textOf('OVERVIEW.md'), ids: allIntentIds() }));
} else if (args.includes('--json')) {
  console.log(JSON.stringify(queueData(collectEntries(), { knownIds: allIntentIds() }), null, 2));
} else {
  process.stdout.write(formatQueue(collectEntries(), { knownIds: allIntentIds() }));
}
