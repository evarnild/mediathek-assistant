# Backlog

Future work the owner has named but not yet turned into an intent.
Each entry becomes an intent with `/intent` when its time comes: the
checklist is the raw material, and the intent and spec make it precise.
Nothing here is accepted, planned or queued; `npm run queue` doesn't list
it.

## Distil a tagger for the Mediathek assistant

*Added 2026-12-07 by the owner. Wording kept as given.*

**When:** only after the assistant's session 1, so the API client and cache
already exist. That means §2 (the client) is merged. Session 1 is
`OUTLINE.md` steps 1.1–1.3.

**Likely shape:** an experiment, or a feature if it plugs into the search
worker. It probably touches the reviewed paths: a teacher prompt in
`src/mediathek/prompts/`, model calls, and a new dependency (TRL, PEFT,
MLflow).

In one or two sessions, distil a small programme tagger from a frontier
model, using MediathekViewWeb descriptions. You then have a real
student-versus-teacher comparison of your own, and the tagger can plug into
the Mediathek assistant.

- [ ] Pull about 2,000 programme descriptions across channels and genres
      with the cached API client (one request per second, no videos).
- [ ] Define a small taxonomy (10–15 topics plus genre) and write the
      teacher prompt with a JSON schema.
- [ ] Label all descriptions with the frontier model; drop outputs that fail
      the schema; hand-check 50 and note the teacher's error rate.
- [ ] Split by series into train, validation and a 200-item frozen holdout.
- [ ] Train a LoRA adapter on a current small open instruct model (around 1B
      parameters) with TRL and PEFT, on a free notebook GPU or a rented
      GPU. Track the run with MLflow (week 4 of the Python thread).
- [ ] Evaluate on the holdout: per-label F1 for student and teacher, cost
      per 1,000 descriptions, latency.
- [ ] Write three honest sentences in `notes/distillation.md`: how close the
      student got, what it cost, and where it failed.
- [ ] Optional: let the Mediathek assistant's search worker call the student
      to tag hits, with fallback to the frontier model on invalid output.

**Keep the facts straight:** descriptions are public film-list data, the
labels come from a model and your own checks, and the result is a
prototype, not ZDF data or a ZDF system.

**Open points to settle in its intent:**

- **The usage terms.** About 2,000 descriptions means many requests to
  MediathekViewWeb, which publishes no terms (`PROGRESS.md`, open
  question from §2).
- **Where the labelled dataset lives.** Under gitignored `data/`, since
  `OUTLINE.md` says not to publish the dataset.
- **The token budget for the teacher run.**
