// The one push an agent may make. Pure: no git, no fs. The git
// half is push-branch.mjs. It pushes the intent's own branch, as a single
// explicit refspec, and nothing else: no force, no mirror, no --all, no tags,
// no delete, no `+` refspec.

/** Branches that are never pushed here, whatever the caller asks. */
const PROTECTED = new Set(['main', 'stable']);

/** Exit codes. */
export const EXIT = { ok: 0, rejected: 1, refused: 1, unreachable: 3 };

/** Pushes are capped at 60 s (a missing credential must end, never hang). */
export const PUSH_TIMEOUT_MS = 60_000;

/** The prompt-free environment: arguments stay exactly pushPlan's array. */
export const PROMPT_FREE_ENV = { GIT_TERMINAL_PROMPT: '0', GCM_INTERACTIVE: 'never', LC_ALL: 'C', LANG: 'C' };

const refspec = (b) => `refs/heads/${b}:refs/heads/${b}`;

/**
 * What to run, or why not. `verdict` is holder-lib's `holderVerdict`, `who` is whoami's `{ok, who, error}`.
 *
 * @returns {{args:string[]}|{refused:string}|{skipped:string}}
 */
export function pushPlan({ id, branch, intentBranch, verdict, hasOrigin, who, hasUpstream }) {
  if (!who?.ok) return { refused: `cannot tell who this clone is: ${who?.error ?? 'whoami failed'}` };
  if (PROTECTED.has(branch)) return { refused: `${branch} is never pushed by push-branch (only deliver pushes main)` };
  if (!intentBranch || branch !== intentBranch) {
    return { refused: `${branch} is not intent \u00a7${id}'s branch (${intentBranch ?? 'none found'}); push-branch pushes only that` };
  }
  if (verdict?.state === 'other') return { refused: verdict.message };
  // A repository with no remote is supported (deliver skips its push too): nothing to push to is not a refusal.
  if (!hasOrigin) return { skipped: 'no remote named origin: nothing pushed' };
  return { args: ['push', ...(hasUpstream ? [] : ['--set-upstream']), 'origin', refspec(branch)] };
}

/**
 * Turns git's result into one of four endings. `before`/`after` are the
 * remote-tracking tip (`origin/<b>`) around the push, or null when absent.
 *
 * @returns {{kind:'pushed'|'up to date'|'rejected'|'origin not reached', code:number, text:string}}
 */
export function classifyPush({ code, stderr = '', before = null, after = null, branch }) {
  if (code === 0) {
    if (/up[- ]to[- ]date/i.test(stderr) || (before && before === after)) return { kind: 'up to date', code: EXIT.ok, text: `up to date: origin/${branch} already has this branch` };
    const range = before ? `${before.slice(0, 7)}..${(after ?? '').slice(0, 7)}` : `(new) ${(after ?? '').slice(0, 7)}`;
    return { kind: 'pushed', code: EXIT.ok, text: `pushed ${range} to origin/${branch}` };
  }
  if (/\[rejected\]|non-fast-forward|fetch first|\[remote rejected\]/i.test(stderr)) {
    return {
      kind: 'rejected',
      code: EXIT.rejected,
      text: [
        `rejected: origin/${branch} has commits this branch lacks (the other computer pushed). Nothing was changed on origin, and push-branch never forces.`,
        'Look first:  git fetch origin',
        `             git log ${branch}..origin/${branch}`,
      ].join('\n'),
    };
  }
  return {
    kind: 'origin not reached',
    code: EXIT.unreachable,
    text: `origin not reached (offline or no credentials). Nothing was lost: the next push-branch will carry these commits.`,
  };
}
