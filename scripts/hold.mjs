#!/usr/bin/env node
// `npm run hold -- <id> [--check] [--no-fetch] [--trailer "<line>"]...`
//
// Sets intent <id>'s `holder:` to this clone's <handle>@<computer> with one
// commit on main (`§<id>: held by <who>`). Run it from the main checkout, only
// on the person's explicit request in the conversation. When the intent has a
// branch (here or on origin) it fetches first, brings the local branch to
// origin's, writes the same one-line change on the branch, and pushes the
// branch through push-branch, so the other computer sees the handover. With no
// branch it makes only the main commit (main is pushed by deliver, not here).
// `--check` writes nothing: it prints whether the intent is mine, free or held
// by another, as this computer sees it (exit 0, 0, 1).
import { whoami } from './maintainers-io.mjs';
import { setHolder } from './holder-lib.mjs';
import { commitHolder, mainIntent } from './holder-io.mjs';
import { mainCheckout } from './session-io.mjs';
import { bringToOrigin, describeBranch, fetchOrigin, hasOrigin, intentRefs, metadataAt, runPushBranch, verdictHere } from './branch-copy-io.mjs';
import { commitFileOnBranch } from './branch-commit-io.mjs';
import { ageText } from './branch-copy-lib.mjs';

const args = process.argv.slice(2);
const id = args.find((a) => /^\d+$/.test(a));
const check = args.includes('--check');
const trailers = args.flatMap((a, i) => (args[i - 1] === '--trailer' ? [a] : []));

const fail = (message, code = 1) => {
  console.error(`hold: ${message}`);
  process.exit(code);
};
if (!id) fail('usage: npm run hold -- <id> [--check] [--no-fetch] [--trailer "<line>"]...');

const root = mainCheckout(process.cwd());
const me = whoami(root);
if (!me.ok) fail(me.error);
const fetched = fetchOrigin(root, { noFetch: args.includes('--no-fetch') });
if (fetched.line) console.warn(`hold: ${fetched.line}`);
const intent = mainIntent(root, id);
const seen = describeBranch(root, id, intentRefs(root).get(id), { me: me.who });
if (seen?.conflict) fail(`\u00a7${id} is on more than one branch (${seen.names.join(', ')}). Delete or rename all but one.`);
// --check on an intent nothing records: free, with a warning, the way spawn treats it.
if (!intent && !seen && check) {
  console.warn(`hold: main has no intents/${id}-*/ folder, so nothing records a holder; treating \u00a7${id} as free.`);
  console.log(`\u00a7${id} is free (no holder yet).`);
  process.exit(0);
}
if (!intent && !seen) fail(`main has no intents/${id}-*/ folder, so there is nothing to hold. Commit the intent on main first.`);

const verdict = verdictHere(root, id, seen, me.who);
if (check) {
  console.log(verdict.state === 'other' ? verdict.message : `\u00a7${id} is ${verdict.state === 'mine' ? `held by you (${me.who})` : 'free (no holder yet)'}.`);
  process.exit(verdict.state === 'other' ? 1 : 0);
}
if (verdict.state === 'mine') {
  console.log(`\u00a7${id} is already held by ${me.who}; nothing to do.`);
  process.exit(0);
}

/** what the person is told before a branch held elsewhere is taken over. */
function handoverNotice() {
  if (verdict.state !== 'other' || seen?.remoteTipUnix == null) return;
  const age = ageText(Math.floor(Date.now() / 1000) - seen.remoteTipUnix);
  console.log(
    seen.staleDays
      ? `origin/${seen.branch} is stale: last pushed ${age} ago from ${verdict.holder}, more than 7 days, so it is probably abandoned there. Taking it over.`
      : `last pushed ${age} ago from ${verdict.holder}; work there may be unpushed`,
  );
}

/** bring the local branch to origin's before any write; refuse (nothing rewritten) when that is not a fast-forward. */
function bringBranch() {
  if (!seen) return;
  if (seen.pick.note === 'diverged') {
    fail(`${seen.branch} and origin/${seen.branch} have diverged; nothing was changed. Look: git log ${seen.branch}..origin/${seen.branch} and git log origin/${seen.branch}..${seen.branch}; decide which to keep (nothing is forced).`);
  }
  const moved = bringToOrigin(root, seen.branch);
  if (moved.state === 'dirty') fail(`${seen.branch} is checked out at ${moved.path} with uncommitted changes, so it cannot be brought to origin/${seen.branch}. Commit or stash there first.`);
}

handoverNotice();
bringBranch();
if (intent) {
  const done = commitHolder(root, id, intent, me.who, trailers);
  if (!done.ok) fail(done.why);
  console.log(`\u00a7${id} is now held by ${me.who} (${done.hash} on main, not pushed).`);
} else {
  console.log(`main has no intents/${id}-*/ folder; \u00a7${id} is held on its branch only (main is not pushed from here).`);
}
if (!seen) {
  console.log(`No branch exists for \u00a7${id}, so the other computer sees the new holder once main is pushed (deliver pushes it).`);
  process.exit(0);
}

const onBranch = metadataAt(root, seen.branch, id);
if (!onBranch) fail(`${seen.branch} has no intent folder for \u00a7${id}; its holder was not written.`);
const wrote = commitFileOnBranch(root, seen.branch, `${onBranch.dir}/metadata.yml`, setHolder(onBranch.text, me.who), `\u00a7${id}: held by ${me.who}`);
if (!wrote.ok) fail(`the holder is on main but not on ${seen.branch}: ${wrote.why}`);
console.log(`The same holder line is committed on ${seen.branch} (${wrote.hash}).`);
if (!hasOrigin(root)) process.exit(0);
const pushed = runPushBranch(root, id);
console.log(`${pushed.stdout}${pushed.stderr}`.trim());
process.exit(pushed.status === 0 || pushed.status === 3 ? 0 : 1);
