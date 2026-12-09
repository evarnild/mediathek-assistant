# Distilling a programme tagger: student against teacher

Status: skeleton. No result has been produced. The experiment (§6,
`experiments/tagger/README.md`) has not been run; fill this in from
`data/tagger/results/results.md` after the owner's runs.

Prototype on public MediathekViewWeb film-list data. Not ZDF data and not a ZDF system.

## Setup

- Teacher: (model, date)
- Student: (model and revision, LoRA settings, GPU)
- Data: (descriptions pulled, labelled, dropped for schema failures; split sizes; split manifest hash)
- Hand check: (50 items, teacher error rate)

## Per-label F1 on the holdout

| label | support | teacher (vs hand check) | student (vs teacher) | student (vs hand check) |
| --- | ---: | ---: | ---: | ---: |
| | | | | |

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
