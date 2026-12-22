// The git half of the inbox: reads the queue, each branch's distance
// behind main, the sessions waiting on the owner and the live-check evidence
// links, and hands them to inbox-lib. Shared by inbox.mjs and sessions.mjs, so
// both list the same items.
import { parseBranch } from './intent-check-lib.mjs';
import { RANKS, answerWords, behindRows, inboxItems } from './inbox-lib.mjs';
import { whoami } from './maintainers-io.mjs';
import { queueData } from './queue-lib.mjs';
import { queueIo } from './queue-io.mjs';
import { git, readEvents } from './session-io.mjs';
import { branchFor, latestEventByWorktree, parseWorktreeList, pathKey, sessionState } from './session-lib.mjs';
import { parseAutoColumn, stopKind } from './stops-lib.mjs';

/** The text of review.md's `## Live check` section (up to the next `## ` heading), or ''. */
function liveCheckSection(text) {
  const m = /^##[ \t]+Live check[ \t]*\r?\n([\s\S]*?)(?=^##[ \t]|(?![\s\S]))/im.exec(text ?? '');
  return m ? m[1] : '';
}

/**
 * The live checker's private page: the last http(s) URL inside review.md's
 * `## Live check` section (a later round's page replaces an earlier one), or
 * null. Reads both `page: <url>` and `Evidence page (private): <url>`.
 */
export function reviewPageLink(text) {
  const urls = liveCheckSection(text).match(/https?:\/\/[^\s<>)\]]+/g) ?? [];
  const last = urls.at(-1);
  return last ? last.replace(/[.,;:]+$/, '') : null;
}

/** `{ id, session }` for every worktree on an intent branch, from the shared hook event log. */
function sessionRows(root) {
  const latest = latestEventByWorktree(readEvents(root));
  return parseWorktreeList(git(root, 'worktree', 'list', '--porcelain'))
    .map((wt) => ({ id: wt.branch ? (parseBranch(wt.branch)?.id ?? null) : null, session: sessionState(latest.get(pathKey(wt.path))) }))
    .filter((r) => r.id);
}

/**
 * The inbox items for the repository at `root`. `behind` is computed here
 * (`git rev-list --count <branch>..main` per open intent with a branch), so
 * `npm run inbox` and `npm run sessions` list the same `rebase <id>` items.
 * A live-check stop's evidence link is read from review.md on the intent's
 * branch, else from main.
 */
export function loadInbox(root) {
  const io = queueIo(root);
  const who = whoami(root);
  const myself = who.ok ? who.who : null; // no person for this clone: no holder is judged (as before maintainers.yml)
  const data = queueData(io.collectEntries(), { knownIds: io.allIntentIds() });
  const { problems: _problems, ...groups } = data;
  const entries = Object.values(groups).flat();
  const behind = behindRows(entries, (branch) => {
    const n = io.tryGit('rev-list', '--count', `${branch}..main`);
    return n === null ? Number.NaN : Number(n);
  });
  const reviewLinks = {};
  for (const e of entries) {
    if (stopKind(parseAutoColumn(e.auto).stopped) !== 'live-check') continue;
    const path = `intents/${e.id}-${e.slug}/review.md`;
    const text = io.tryGit('show', `${branchFor(e)}:${path}`) ?? io.tryGit('show', `main:${path}`);
    const link = reviewPageLink(text);
    if (link) reviewLinks[e.id] = link;
  }
  const items = inboxItems(entries, { behind, reviewLinks, sessions: sessionRows(root), me: myself });
  // An unknown clone must not look normal: one item first, naming what whoami says.
  if (!who.ok) items.unshift({ id: 0, title: 'This clone has no known person', stop: who.error, kind: 'whoami', answer: answerWords('whoami', 0), rank: RANKS.whoami });
  return items;
}
