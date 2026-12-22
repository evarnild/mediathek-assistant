---
name: live-check
description: Run the owed live check of a mediathek-assistant intent with a fresh mediathek-assistant-live-checker agent, re-check two of its steps, publish a private evidence page and write the result into review.md's ## Live check. Coordinator only. Invoke as /live-check <id>; /auto calls it.
metadata:
  owner: eric.varnild
  version: 0.5.0
  scope: repository
  status: experimental
  review-tier: reviewed
---

# /live-check — the agent runs the owed live check, the maintainer approves it

You are the **coordinator** (the main checkout). The policy is
`REVIEW-POLICY.md` → "Live checks"; read it first, every time.
`live_checked:` is **not** yours to record: it is the maintainer's approval of the
page this skill publishes (policy → "Who records it"), and you write it only
on their words, as `/deliver` and `intents/README.md` say.

## 0. Preconditions (stop and say which failed)

- You are the coordinator; the argument is an intent id.
- The intent's **current** `review.md` (on its branch) says `live-check:
  owed`, and it has run after the KonMari step (`konmari.md` exists, or the
  run recorded that the step was skipped), so the code checked is the tidied
  code. `not-needed` means there is nothing to run: say so and stop.
- The worktree exists and is clean (`npm run sessions`); its commit is the
  reviewed commit or, after KonMari, a commit whose only later changes are
  `review.md`, `review-history.md`, `metadata.yml`, `konmari.md`, files under the intent's
  `live-check/` folder, or the tidy-up commits.
- Nothing heavy is running (an end-to-end or mutation run in any worktree): this
  skill runs alone (`CLAUDE.md`: heavy steps are staggered).
- What the steps need is installed (the product's dependencies; for a UI, the
  browser driver the project uses). If not, say so; do not install anything
  silently on the owner's behalf beyond the project's documented setup.

## 1. Brief and launch

Evidence folder: `../mediathek-assistant-wt/live-checks/<id>-r<round>/` relative to the main checkout
(create it; it is outside every repo, and its files are not committed as they are: step 5 commits a copy. Your own re-run in step 2 goes to its sibling `<id>-r<round>-coord/`, created then). Launch one
`mediathek-assistant-live-checker` (Claude agent; `.codex/agents/` twin for Codex)
with a brief holding only:

- the intent's `spec.md` acceptance criteria, or otherwise `intent.md`'s
  outcome (a fix, refactor, adjustment or experiment has no spec), pasted;
- `review.md`'s `## Live check` section, pasted (steps with their tags);
- the worktree path, its dev port (`CLAUDE.local.md`), the commit to check;
- the evidence folder (`npm run deliver` deletes it, and the `-coord` sibling, on delivery: copy
  anything worth keeping into the repo first, under `docs/`;
  the fallback page of step 4 is the exception, it lives in the repo);
- the safety rules of `/auto` step 10, plus those of the agent's own file
  (never touch real user data, never push, set a clone's push URL to
  `DISABLED` first, never launch a Claude session, never edit `~/.claude/`,
  never record a gate);
- the reading restriction: not the diff, not `plan.md`, not `konmari.md`, not
  the rest of `review.md`.

Do not paste the findings, the verdict or anything else from the review.

## 2. Check its account

Read `result.md` and the evidence. Then **re-run, yourself, at least one
`fail` step and one `pass` step** (all of them when there are only a few).
Re-run with the agent's setup: its script. Everything the re-run writes
(screenshots, script output, the product's data) goes under
`../mediathek-assistant-wt/live-checks/<id>-r<round>-coord/` (create it); where the
checker's script takes an output folder argument, pass the `-coord` folder;
still never real user data
(`/auto` step 10). A step's re-run that disagrees with the agent's account is
a **live check mismatch**: stop (`/auto` reason `live check mismatch`, which
is not the review's `re-check mismatch`), name the step, and do not publish. With no `fail` step, re-run two `pass` steps.

## 3. A failed step is a finding 

A step the agent marked `fail` and your re-run confirms becomes a finding of
the round: "Needs rework:" when an AC or the step's "you should see" says
what is right, else "Needs decision:". Add it to `review.md` under
`## Findings` (severity by the policy) and set the verdict `rework`. Under
`/auto` it then goes to rework and a new round against the cap, or a stop,
like any review finding. A step the agent could not do for a reason outside
the policy's "What only you can do" is `not done`, with its reason: make it
an `owner only` step in the summary; it is not a defect.

## 4. Publish the private page

Publish a **private** page through the artifacts server's `publish_files`
(`claude-artifacts`): HTML with the intent and title, the commit checked,
one block per step (tag, who did it, what was done, what was seen, result,
the screenshots inline, the recordings as files), and the owner-only steps
with their instructions, so a maintainer can run them. Keep it to the steps and
the product's screenshots: no prompt text, no personal data. If that server is
unavailable, write the page as a local HTML file in the repo, under
`intents/<id>-<slug>/live-check/`, with the screenshots it shows (reduced, at
most 1280 px wide and about 3 MB in all); commit it on the intent's branch and
link it from `review.md`. It never goes in `../mediathek-assistant-wt/live-checks/`
(delivery deletes that); publish nowhere else. Never change who can see the page.

## 5. Write `## Live check` and commit

In `review.md`'s `## Live check` (keep the steps), add:

- `result: pass`, `fail`, or `pass pending owner` (the agent's steps pass
  and an owner-only step or an `agent, owner judges` step is open);
- one line per step: its tag and its result;
- the page link.

Also commit a **copy of the evidence** in the intent folder, so a maintainer on
another computer can read what they approve:

- `live-check/result.md`: the agent's `result.md` with local paths replaced,
  the worktrees folder by `<worktrees>` first, then `C:/Users/<name>/...` by `<home>`;
- the fewest screenshots that show each judged step, scaled to at most 1280 px
  wide, as `live-check/step-<n>-<what>.png`, at most 3 MB in all (drop the
  rest; nothing private on screen);
- no recordings.

Link them from `## Live check` by relative path (`live-check/result.md`,
`live-check/step-1-board.png`) beside the page's link. Commit `review.md`, these
`live-check/` files and, when step 4 wrote the fallback page, that page, in one
commit on the branch, on top of the reviewed commit
(`REVIEW-POLICY.md` → "Merging", rule 1):
`§<id>: live check result`, then the coordinator runs `npm run push-branch -- <id>` (the checker
never pushes). Do not touch `metadata.yml`.

## 6. Tell the maintainer

One block: the `result:` line, the page link, the owner-only steps (and the
`agent, owner judges` steps whose evidence they must judge), and "approve it
or tell me what is wrong". If the evidence for a judged step is not enough,
the maintainer says so and that step becomes `owner only`. Do not record
`live_checked:` until the maintainer approves in the conversation (`by-agent`,
as `YYYY-MM-DDTHH:MMZ by-agent <handle>@<computer>`, with their words and the
page link; the person is `npm run whoami`'s, never taken from a message), or
write it themselves (`YYYY-MM-DDTHH:MMZ <handle>@<computer>`). Any maintainer may approve it, reading the committed copy. When another person holds the intent, say so and get a confirming yes before recording (`intents/README.md` → "Any maintainer, any gate").
