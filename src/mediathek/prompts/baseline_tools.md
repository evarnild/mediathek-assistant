<!-- Every text the baseline's model reads besides the system prompt (baseline.md): tool and
argument descriptions, and the messages the loop sends back. One `## <name>` section per text.
Placeholders, filled in by `baseline.py`: `{problems}` (the validation problems: the
tools and the loop), `{reminder}` (the loop, in `invalid_answer`), `{detail}` (the client's
error text: the tools), `{count}` (the number of cut cues: the subtitles tool) and
`{channels}` (the configured channel spellings: the search tool's `channel` argument). -->

## search
Search the Mediathek film list. Returns one line per programme: id, date, channel, duration, title, topic, whether subtitles exist, and the start of the description.

## search.terms
Search terms, matched in title, topic and description.

## search.channel
Restrict the search to one channel. Spell it exactly as one of these: {channels}.

## search.since
Earliest broadcast date, as YYYY-MM-DD.

## search.size
Number of programmes to return, 1 to 25.

## subtitles
Read the subtitles of a programme returned by an earlier search, as [hh:mm:ss] lines.

## subtitles.hit_id
The id of a programme returned by an earlier search of this conversation.

## answer
Finish: give the overview as groups of programmes (hit_id and a short summary each), quotes from subtitles you read, and open questions.

## reminder
Call the answer tool to finish.

## invalid_answer
error: invalid answer ({problems}). {reminder}

## not_run
error: not run, call answer alone

## invalid_arguments
error: invalid arguments ({problems})

## bad_date
error: since must be a date like 2025-07-31

## search_failed
error: search failed: {detail}

## no_hits
no hits

## unknown_hit
error: unknown hit id (use an id from a search result of this run)

## no_subtitles
error: this programme has no subtitles

## subtitles_unavailable
error: no subtitles: expired or missing

## subtitles_failed
error: subtitles failed: {detail}

## no_cues
(no cues)

## cut
… (cut: {count} more cues)

## no_such_tool
error: no such tool
