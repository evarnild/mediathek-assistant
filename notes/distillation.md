# Distilling a programme tagger: student against teacher

Status: skeleton. No result has been produced. The experiment (§6,
`experiments/tagger/README.md`) has not been run; fill this in from
`data/tagger/results/results.md` after the owner's runs.

Prototype on public MediathekViewWeb film-list data. Not ZDF data and not a ZDF system.

## Setup

- Teacher: (model, date)
- Student: (model and revision, LoRA settings, GPU)
- Data: (descriptions pulled, labelled, dropped for schema failures; split sizes; split manifest hash)
- Hand check: (50 items from the holdout, labelled blind by the owner; teacher error rate)
- Package versions: (`pip freeze` of the eight in `experiments/tagger/requirements.txt`, taken at the first GPU run)
- Sampling bias: (the pull searched 10 query terms x 8 channels, so the set leans toward those themes; 8 items per series at most)
- Teacher's scoring basis: (about 50 hand-checked items, labelled blind, so its F1 is noisy; it cannot be scored against its own labels)

## Per-label F1 on the holdout

| label | support (holdout) | support (hand check) | teacher (vs hand check) | student (vs teacher) | student (vs hand check) |
| --- | ---: | ---: | ---: | ---: | ---: |
| | | | | | |

## Cost and latency

| | cost per 1,000 descriptions (USD) | latency mean (s) | latency p95 (s) |
| --- | ---: | ---: | ---: |
| teacher | | | |
| student | | | |

## Three honest sentences

1. How close the student got: (to fill)
2. What it cost: (to fill)
3. Where it failed: (to fill)

## Short quoted examples

(to fill: a handful of short quoted descriptions only)
