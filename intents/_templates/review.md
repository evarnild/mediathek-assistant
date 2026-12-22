<!-- generated-by: mediathek-assistant/review@<version> -->
# §<id> review, round <n> — <title>

<!-- Aim for 200 lines or fewer, quoted hunks aside. Each of the three paragraphs below
     is one line and starts with `**`, so no reader takes it for a header field. -->
**What changed.** <one sentence>

**Verdict.** <the words for the verdict, from the table below>

**You.** <the next step, with the words to type>

verdict: attest | escalate | rework
tier: automated | attested | reviewed
reviewed-commit: <hash>
round: <n>
sampled: no
run: auto | manual
live-check: owed | not-needed
diff-read: not-needed | needed — <reason>
sample-result: clean | found — <what>   (added after merge, by the coordinator)

<!-- The `**Verdict.**` words, by verdict (rows start with `|`, so no reader takes them for fields):
| attest | attest — no finding needs rework; approve if you agree (Attested tier: this report is the review). |
| escalate, diff-read: not-needed | escalate — no finding needs rework; Reviewed tier: read `## Read before approving`, then approve. |
| escalate, diff-read: needed | escalate — no finding needs rework; Reviewed tier: read `## Read before approving` and read the diff: <reason>. |
| rework | rework — <n> findings need rework, <m> of them your decision. |
-->

## Findings

<!-- "None" when there are none. One finding per block, in this form:
**F1 · HIGH** `file:line` — <what is wrong>.
Needs rework: <the minimal fix>
or, when the fix picks between behaviours or changes what the spec or plan says:
Needs decision:
a) <option> · b) <option>
Recommend a: <reason, one line>
or, for a note that needs no change:
Worth a look.
Severities: CRITICAL, HIGH, MEDIUM, LOW (REVIEW-POLICY.md). -->

## The change

- `<file or group>` — what it does now that it did not before, in plain
  words, and the spec B/AC (or plan step) it serves.

## Read before approving

<!-- Required on the Reviewed tier, optional on Attested. -->
- `<file>:<lines>` — the hunk as it is (quoted, not tidied), then one or two
  sentences: what it does and why it is right (the test, rule or policy text
  that shows it). Second reading: agrees | <its objection>.

## Live check

- owed: <rule 1, 2 or 3 from "Live checks", and which Not-checked item>
- steps (each tagged `agent` | `agent, owner judges` | `owner only — <reason>`):
  1. [agent] <command and port> → <input or fixture> → <what to do>
     — you should see: <the observable result>
- once `/live-check` has run, add: `result: pass | fail | pass pending owner`,
  one line per step (tag, result), and the link to the private page.
<!-- or, when not needed: "not needed — <why>" -->

## Not checked

- <what this run could not assess, and why — be specific; this list is the
  harness backlog>

## Earlier rounds

<!-- Round 2 on. One line per earlier round; the rounds themselves are in review-history.md. -->
- r<n>: <verdict> — F1 fixed, F2 decided b (<who>)

---
Evidence: what the verdict rests on.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| … | … | findings (2) |

## Type check

<output of npm run check:intent>

## Mutants

| Mutant | Result |
| --- | --- |
| <the change tried> | survived / killed by <test> |

<!-- One row per mutant, survivors first. -->

## Verified myself vs. taken on trust

- <which commands actually ran, with results; a re-run by the coordinator is marked **Coordinator, re-run**>

<!-- `## KonMari check` comes last, after this section: appended by /konmari
     (its section 5); /review never writes this heading. -->
