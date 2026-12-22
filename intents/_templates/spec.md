# §<id> spec — <title>

<!-- Aim for 250 lines or fewer. Nothing checks it. -->

Accepted intent: [intent.md](intent.md)

Written against `main` at `<short hash>`. <Which intents are in review or unbuilt
and touch the same files; who "a maintainer" is, if it matters.> The behaviours
are written as if every recommendation below is taken; a line that depends on
one is marked *(Q<n>)*.

The spec decides **what** gets built. It does not repeat existing sources: it points
at them and records the decisions that have no other home.

## Decisions

<!-- What you decide: one sentence naming the open items and the gate.
     Open items:  "Answer Q1-Q4 (or say all recommended), then `spec_accepted`."
     Nothing open: "Nothing open: accept or say what to change." -->
What you decide: <Answer Q1-Q4 (or say all recommended), then `spec_accepted`.>

### Open questions

<!-- One item per question, in this form; "None" when empty.
**Q1. <question>** (<the B or AC it decides>)
a) <option> · b) <option> · c) <option>
Recommend a: <reason, one line>
-->

**Q1. <question>** (<the B or AC it decides>)
a) <option> · b) <option>
Recommend a: <reason>

### Weak points

<What this spec cannot guarantee, or took on trust. "None" when empty.>

### Answers and amendments

<!-- An answer is one bullet; the item's Recommend line gains `→ taken: <letter>`:
- <YYYY-MM-DDTHH:MMZ> <handle>@<computer>: "<the words>" — Q1 a, Q2 b
A non-recommended answer edits its *(Q<n>)* lines before the gate is recorded.
An amendment after the gate is a bullet A<n>: who, when, the words, the source
(`plan G2`, `review r2 F3`) and the B or AC changed. The changed line is edited
in place and marked *(A<n>)*. "None" when empty. -->
None.

## Sources that apply

<!-- Keep one: product | kit tooling -->

Product:

| Source | What it settles |
| --- | --- |
| `docs/…` | <a decision or constraint, quoted> |
| `intents/<id>-…` | <a prior decision this builds on> |
| external docs (API, policy) | <the passage that binds this, with a link> |

Kit tooling:

| Source | What it settles |
| --- | --- |
| `REVIEW-POLICY.md` → "<section>" | <the passage amended, quoted> |
| `intents/README.md` → "<section>" | <the passage amended, quoted> |
| §<id> spec | <the earlier decision this builds on> |
| `scripts/<file>` `<symbol>` | <what the script reads or writes, and who reads it> |

## Behaviour

<What the system (or the kit) does, as observable behaviour. Number each item (B1, B2, …)
so plan.md and the tests can cite it.>

## Interpretations

<Every place the sources are ambiguous: the reading chosen and why. Each one
becomes a code comment at its implementation site.>

## Acceptance criteria

<Checkable statements, each mapped to a test or a live check. Example: "AC1:
a message with no order number gets the clarifying reply (test:
triage.test.ts)".>

## Non-functional

<!-- Keep one: product | kit tooling -->

Product:

- **Boundaries:** <which module owns the logic, per CLAUDE.md>
- **Data:** <personal data touched, where it is stored, for how long>
- **Model use:** <which calls, prompt location, cost and latency budget,
  behaviour when the model is down or wrong>
- **Autonomy:** <what the agent may do without a human: answer, act, escalate>

Kit tooling:

- **Git safety:** <what it may write, push or delete; tests run in a temp dir, never the real repo or remote>
- **Records others read:** <files, header keys, headings, stop reasons, gate forms it touches; old forms still accepted>
- **Size and lint:** <files near 500 lines, `budget:` lines, the warning cap>
- **Same words in several files:** <sentences a test pins (e.g. `gate-forms-docs.test.mjs`), and which copies change together>
- **Skill versions:** <which `SKILL.md` stamps bump>

## Out of scope

<What this deliberately does not do.>

## Assumptions I made

<…>
