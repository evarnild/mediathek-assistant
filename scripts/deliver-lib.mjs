// Pure logic behind `npm run deliver`: the merge preconditions of
// REVIEW-POLICY.md → "Merging", the metadata.yml bookkeeping edit,
// the resumable step plan and the merge message. No git, no fs: tested in
// deliver-lib.test.mjs. The git half is scripts/deliver.mjs.

/** The seven steps of a ship run, in order. */
export const STEPS = [
  { id: 'live-check', label: 'record the live check on the branch' },
  { id: 'preconditions', label: 'check the merge preconditions' },
  { id: 'merge', label: 'merge --no-ff into main' },
  { id: 'verify', label: 'npm run verify on main' },
  { id: 'bookkeeping', label: 'bookkeeping commit (metadata.yml)' },
  { id: 'push', label: 'push main to origin (when there is one)' },
  { id: 'remove', label: 'remove the worktree and delete the branch' },
];

/**
 * The step plan: each step is `done` when its effect is already there,
 * `n/a` for the live check when the owner didn't give their word and for the
 * push when the repository has no `origin` (a local-only repository: nothing
 * to push to, so the step is skipped, not failed), and `todo` otherwise. A
 * re-run therefore resumes where the last one stopped.
 *
 * @param {{liveCheckRequested:boolean, liveCheckRecorded:boolean, merged:boolean,
 *          bookkept:boolean, pushed:boolean, cleanedUp:boolean, hasRemote?:boolean}} s
 */
export function planSteps(s) {
  const doneBy = {
    'live-check': s.liveCheckRecorded || s.merged,
    preconditions: s.merged,
    merge: s.merged,
    verify: s.bookkept,
    bookkeeping: s.bookkept,
    push: s.pushed,
    remove: s.cleanedUp,
  };
  return STEPS.map((step) => {
    if (doneBy[step.id]) return { ...step, status: 'done' };
    if (step.id === 'live-check' && !s.liveCheckRequested) return { ...step, status: 'n/a' };
    if (step.id === 'push' && s.hasRemote === false) return { ...step, status: 'n/a' };
    return { ...step, status: 'todo' };
  });
}

/** Ways a line that mentions a reason says there is none (one alternative each; deliver-lib.test.mjs has a phrase per entry). */
const NO_REASON = [
  /\b(?:no|not|without|missing)\s+(?:\w+\s+)?reason\b/i, // "no reason found"
  /\breason\s+(?:not|unknown|missing|unclear)\b/i, // "reason unclear"
  /\breason\s*:\s*(?:none|unknown|n\/a|tbd)\b/i, // "reason: none"
  /\bnot\s+(?:stated|given|explained)\b/i, // "the reason was not given"
  /\b(?:is|was)n['’]t\s+(?:stated|given|explained)\b/i, // "the reason isn't stated"
  /\bto be (?:decided|determined)\b|\bleft to the owner\b/i, // "reason to be decided by the owner"
];

/**
 * Whether review.md states why a ROUTE is fine (REVIEW-POLICY.md says only
 * "ROUTE with the reason already stated in review.md"). Interpretation: in
 * the current round only (everything before a `# Round N (history)` heading;
 * earlier rounds never count), outside the `## Type check` section (which
 * only pastes the tool's output), a line has both the word ROUTE in capitals
 * and the word "reason" ("ROUTE, reason stated", "ROUTE, reason above",
 * "... Reason:"), without saying there is none ("no
 * reason found", "not stated"). A pasted "check:intent -> ROUTE (exit 2)", a
 * Passes row "| 2 | Type check | ROUTE |" or a lowercase "route" in prose say
 * nothing about why, so the run stops and the owner decides.
 */
export function routeReasonStated(reviewText) {
  const negated = (line) => NO_REASON.some((re) => re.test(line));
  let skipped = false;
  for (const line of reviewText.split(/\r?\n/)) {
    if (/^# Round\b/.test(line)) break;
    // `## Earlier rounds` is skipped like `## Type check`: a reason
    // stated about a previous round is not this round's.
    if (/^## /.test(line)) skipped = /^## (?:Type check|Earlier rounds)\b/.test(line);
    if (skipped) continue;
    if (/\bROUTE\b/.test(line) && /\breason\b/i.test(line) && !negated(line)) return true;
  }
  return false;
}

/**
 * The commit hashes a konmari.md lists: the first word of each
 * `- <hash> — ...` bullet under `## Tidied` and `## Reverted` (the tidy-up
 * commits and, for a discarded outcome, their `git revert` commits). Hashes
 * are 7 to 40 hex characters and are matched by prefix. Nothing else in the
 * file counts, so a hash in prose or under "Looked at and left" lists nothing.
 *
 * @param {string|null|undefined} konmariText
 * @returns {string[]}
 */
export function konmariCommits(konmariText) {
  const hashes = [];
  let listed = false;
  for (const line of (konmariText ?? '').split(/\r?\n/)) {
    if (/^## /.test(line)) listed = /^## (?:Tidied|Reverted)\b/.test(line);
    const m = listed ? /^- `?([0-9a-f]{7,40})`?(?=\s|$)/i.exec(line) : null;
    if (m) hashes.push(m[1].toLowerCase());
  }
  return hashes;
}

/**
 * Whether the post-review commit `commit` ({hash, files}) is accepted
 * (REVIEW-POLICY.md → "Merging" rule 1). Accepted when
 *  - it touches only the intent's review.md, review-history.md,
 *    metadata.yml or konmari.md, or files
 *    under its own live-check/ folder (the fallback page; the committed evidence
 *    copy) (the
 *    record is committed on its own, so a discard revert never deletes it), or
 *  - its hash is listed in konmari.md (a tidy-up commit or its revert) and it
 *    touches nothing else inside the intent's folder than konmari.md: a
 *    listed commit may change code, never the intent, spec, plan or gates.
 * A merge commit (`merge: true`) is never accepted: its file list would hide
 * what it brings in.
 */
function commitAccepted(commit, listed, intentDir) {
  if (commit.merge) return false;
  const own = new Set([
    `${intentDir}/review.md`,
    `${intentDir}/review-history.md`,
    `${intentDir}/metadata.yml`,
    `${intentDir}/konmari.md`,
  ]);
  if (commit.files.every((f) => own.has(f) || f.startsWith(`${intentDir}/live-check/`))) return true;
  const hash = commit.hash.toLowerCase();
  if (!listed.some((h) => hash.startsWith(h))) return false;
  return commit.files.every((f) => !f.startsWith(`${intentDir}/`) || f === `${intentDir}/konmari.md`);
}

/**
 * REVIEW-POLICY.md → "Merging", preconditions 1 to 3, from values the caller
 * read out of git. `checkIntent` is left out to evaluate precondition 1 alone.
 * `commits` are those after reviewed-commit, `{hash, files}` each (deliver.mjs);
 * `konmariText` is the intent's konmari.md on the branch, if any.
 *
 * @param {{reviewHeader:Record<string,string>|null, isAncestor:boolean,
 *          commits:{hash:string, files:string[], merge?:boolean}[], konmariText?:string|null,
 *          intentDir:string, checkIntent?:{verdict:'PASS'|'ROUTE'|'FAIL', reasonStated:boolean}}} input
 * @returns {{ok:true}|{ok:false, failed:string, message:string}}
 */
export function checkPreconditions({ reviewHeader, isAncestor, commits, konmariText, intentDir, checkIntent }) {
  const fail = (failed, message) => ({ ok: false, failed, message });
  if (!reviewHeader) return fail('verdict', `${intentDir}/review.md is not committed on the branch.`);
  const verdict = reviewHeader.verdict;
  if (verdict !== 'attest' && verdict !== 'escalate') {
    return fail('verdict', `the committed review.md verdict is "${verdict ?? 'missing'}", not attest or escalate.`);
  }
  if (!reviewHeader['reviewed-commit']) return fail('reviewed-commit', 'review.md has no reviewed-commit.');
  if (!isAncestor) {
    return fail(
      'reviewed-commit',
      `reviewed-commit ${reviewHeader['reviewed-commit']} is not an ancestor of the branch (rebased since the review: a new round is needed).`,
    );
  }
  const listed = konmariCommits(konmariText);
  const stray = commits.filter((c) => !commitAccepted(c, listed, intentDir));
  if (stray.length) {
    const what = stray.map((c) => `${c.hash.slice(0, 7)} (${c.files.join(', ') || 'no files'})`).join('; ');
    return fail(
      'unreviewed-changes',
      `changed since the reviewed commit besides review.md, review-history.md, metadata.yml, konmari.md and the commits konmari.md lists: ${what}.`,
    );
  }
  if (!checkIntent) return { ok: true };
  if (checkIntent.verdict === 'FAIL') return fail('check-intent', 'npm run check:intent reports FAIL for the branch.');
  if (checkIntent.verdict === 'ROUTE' && !checkIntent.reasonStated) {
    return fail('check-intent', 'npm run check:intent reports ROUTE and review.md does not state the reason.');
  }
  return { ok: true };
}

/** Splits text into lines keeping each line's own ending, so an edit can put it back unchanged. */
function splitLines(text) {
  return text.match(/[^\n]*\n|[^\n]+$/g) ?? [];
}

function endingOf(line) {
  if (line.endsWith('\r\n')) return '\r\n';
  return line.endsWith('\n') ? '\n' : '';
}

/**
 * Sets top-level `key: value` lines of a metadata.yml, replacing the whole
 * line (its old comment included) and keeping every other line and each line's
 * ending exactly. Throws when a key is absent: the template always has them.
 */
export function setKeys(text, values) {
  const pending = new Map(Object.entries(values));
  const out = splitLines(text).map((line) => {
    const m = /^([A-Za-z_][\w-]*):/.exec(line);
    if (!m || !pending.has(m[1])) return line;
    const value = pending.get(m[1]);
    pending.delete(m[1]);
    return `${m[1]}: ${value}${endingOf(line)}`;
  });
  if (pending.size) throw new Error(`metadata.yml has no ${[...pending.keys()].join(', ')} line`);
  return out.join('');
}

/**
 * Sets `key: value` after the line of key `after`, keeping every other line
 * and each line's ending. Replaces the key's line when it already exists (an
 * old file has no such line, an empty one has `key:`). Throws if `after` is absent.
 */
export function insertAfterKey(text, after, key, value) {
  const lines = splitLines(text);
  const isKey = (line, k) => new RegExp(`^${k}:`).test(line);
  const at = lines.findIndex((l) => isKey(l, key));
  if (at >= 0) {
    lines[at] = `${key}: ${value}${endingOf(lines[at])}`;
    return lines.join('');
  }
  const i = lines.findIndex((l) => isKey(l, after));
  if (i < 0) throw new Error(`metadata.yml has no ${after} line`);
  const eol = endingOf(lines[i]);
  if (eol) lines.splice(i + 1, 0, `${key}: ${value}${eol}`);
  else lines.splice(i, 1, `${lines[i]}\n`, `${key}: ${value}`); // the anchor was the last line, with no ending
  return lines.join('');
}

/** `merged:`, `delivered:` (the stamp of the person who asked) and `status: done`. */
export function markMerged(text, hash, stamp, who) {
  const merged = setKeys(text, { merged: `${hash}    # merged on ${who}'s explicit request`, status: 'done' });
  return insertAfterKey(merged, 'merged', 'delivered', `${stamp} ${who}`);
}

/** `live_checked:` on a person's word; `words` is quoted, so any " in it becomes '. */
export function markLiveChecked(text, stamp, who, words) {
  return setKeys(text, { live_checked: `${stamp} by-agent ${who}    # ${who}: "${words.replace(/"/g, "'")}"` });
}

/** The arguments of `npm run deliver`. */
export function parseShipArgs(argv) {
  const out = { id: null, liveChecked: null, dryRun: false, cleanup: false, trailers: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--live-checked') {
      out.liveChecked = (argv[++i] ?? '').trim();
      if (!out.liveChecked) throw new Error('--live-checked needs the maintainer words (quoted), not an empty string');
    } else if (a === '--trailer') out.trailers.push(argv[++i] ?? '');
    else if (a === '--dry-run') out.dryRun = true;
    else if (a === '--cleanup') out.cleanup = true;
    else if (/^\d+$/.test(a) && out.id === null) out.id = a;
    else throw new Error(`unexpected argument "${a}"`);
  }
  return out;
}

/** Whether metadata (parsed) already carries the bookkeeping: `status: done` and a merge hash. */
export function isBookkept(metadata) {
  const merged = typeof metadata.merged === 'string' && metadata.merged !== ''; // an empty `merged:` parses as []
  return metadata.status === 'done' && merged;
}

/** Commit message: subject, then the caller's attribution lines after a blank line. */
export function commitMessage(subject, trailers = []) {
  const lines = trailers.map((t) => t.trim()).filter(Boolean);
  return lines.length ? `${subject}\n\n${lines.join('\n')}\n` : `${subject}\n`;
}

/** The merge commit message. */
export function mergeMessage(id, title, trailers = []) {
  return commitMessage(`Merge §${id}: ${title}`, trailers);
}

/**
 * The dry-run's `konmari:` note: what became of the KonMari tidy-up.
 * It informs and never blocks. An adjustment or experiment never runs the
 * step, so it gets no line (null). `konmari: skip` in metadata.yml is
 * `skipped`; otherwise the `outcome:` of the intent's konmari.md
 * (`kept`, `discarded`, `nothing to tidy`), and `not run` when there is no
 * record or its outcome is none of those. The outcome is alone on its line:
 * a discard's reason goes on a separate `reason:` line.
 *
 * @param {{type:string, metadata:object, konmariText:string|null}} input
 * @returns {string|null}
 */
export function konmariLine({ type, metadata, konmariText }) {
  if (type === 'adjustment' || type === 'experiment') return null;
  if (metadata?.konmari === 'skip') return 'konmari: skipped';
  const m = /^outcome:\s*(kept|discarded|nothing to tidy)\s*$/m.exec(konmariText ?? '');
  return `konmari: ${m ? m[1] : 'not run'}`;
}

/** The live-check evidence folders (`<id>-r<round>`, and the coordinator's re-run `<id>-r<round>-coord`) an intent owns, from a listing of live-checks/. */
export function liveCheckFolders(id, names) {
  if (!/^\d+$/.test(String(id))) return [];
  const own = new RegExp(`^${id}-r\\d+(-coord)?$`);
  return names.filter((n) => own.test(n));
}

/**
 * a Stop text when origin's copy of the intent's branch
 * has commits the local one lacks (the other computer pushed to it), else null.
 */
export function remoteStartVerdict({ branch, remoteExists, remoteInLocal }) {
  if (!remoteExists || remoteInLocal) return null;
  return `the other computer pushed to ${branch}; bring it here first: git merge --ff-only origin/${branch} in the worktree`;
}

/**
 * what became of `origin/<b>`. `deleted origin/<b>`
 * when it was deleted, `skipped` when origin has no such branch (or a fetch
 * found none), `LEFT` with the exact command when its tip is not in main, the
 * fetch failed or the delete failed. Never forced.
 *
 * @returns {{text:string, left:string|null}}
 */
export function remoteRemoveVerdict({ branch, fetched = true, remoteExists, remoteInMain, pushOk }) {
  const command = `git push origin --delete ${branch}`;
  if (!fetched) return { text: `could not fetch origin to check origin/${branch}`, left: `delete the remote branch once origin is reachable: ${command}` };
  if (!remoteExists) return { text: `skipped origin/${branch} (origin has no such branch)`, left: null };
  if (!remoteInMain) return { text: `LEFT origin/${branch} (its tip is not in main)`, left: `origin/${branch} holds commits main lacks; look, then run: ${command}` };
  if (!pushOk) return { text: `could not delete origin/${branch}`, left: `run: ${command}` };
  return { text: `deleted origin/${branch}`, left: null };
}
