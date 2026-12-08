<!-- Every text the baseline's model reads besides the system prompt (baseline.md): tool and
argument descriptions, and the messages the loop sends back. One `## <name>` section per text.
`{problems}` and `{reminder}` are filled in by the loop. -->

## search
Search the Mediathek film list. Returns one line per programme: id, date, channel, duration, title, topic, whether subtitles exist, and the start of the description.

## search.terms
Search terms, matched in title, topic and description.

## search.channel
Restrict the search to one channel, for example ZDF.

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
