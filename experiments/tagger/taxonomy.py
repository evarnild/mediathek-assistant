"""The label set, the output schema, validation and the text both models see.

Pure: no I/O, no model library. Every other script in the experiment builds on this.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROMPTS = Path(__file__).parent / "prompts"
DATA_DIR = Path("data/tagger")

# 12 topics, each with a short definition (the teacher prompt and the student prompt show them).
TOPICS: dict[str, str] = {
    "politics": "Politics, government, elections, parties, international relations.",
    "economy": "Business, finance, labour, consumers, housing costs, industry.",
    "society": "Social issues, family, education, migration, religion, everyday life.",
    "history": "Historical events and periods, biographies of the past, archives.",
    "science_tech": "Science, research, technology, digital life, space, medicine research.",
    "nature_environment": "Nature, animals, climate, environment, agriculture, energy transition.",
    "culture_arts": "Literature, film, theatre, visual art, architecture, media, language.",
    "music": "Music, concerts, musicians, opera, bands, festivals of music.",
    "sport": "Sport events, athletes, competitions, fitness.",
    "travel_regions": "Travel, regions, cities, countries, food and local traditions.",
    "health": "Health, illness, medicine for patients, nutrition, psychology.",
    "crime_justice": "Crime, police, courts, investigations, security, true crime.",
}

# Exactly one genre per description.
GENRES: dict[str, str] = {
    "documentary": "Standalone documentary or feature report (not a segment of a magazine).",
    "news_magazine": "News, current-affairs or consumer magazine, and any segment of one.",
    "fiction_series": "Scripted series or episode of a fiction series.",
    "film": "Single feature or TV film (fiction).",
    "entertainment": "Entertainment show, quiz, comedy, cabaret, reality.",
    "kids": "Programme made for children or young people.",
    "talk_discussion": "Talk show, interview, discussion round.",
    "other": "Anything that fits none of the above.",
}

MAX_TOPICS = 3
MAX_DESCRIPTION_CHARS = 1500


def label_names() -> list[str]:
    """Every scored label: one per topic and one per genre, as `topic:<id>` / `genre:<id>`."""
    return [f"topic:{t}" for t in TOPICS] + [f"genre:{g}" for g in GENRES]


def json_schema() -> dict[str, Any]:
    """The JSON schema the teacher is asked to follow (also quoted in the teacher prompt)."""
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["topics", "genre"],
        "properties": {
            "topics": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_TOPICS,
                "uniqueItems": True,
                "items": {"enum": list(TOPICS)},
            },
            "genre": {"enum": list(GENRES)},
        },
    }


@dataclass(frozen=True)
class Label:
    topics: tuple[str, ...]
    genre: str

    def names(self) -> set[str]:
        return {f"topic:{t}" for t in self.topics} | {f"genre:{self.genre}"}

    def as_json(self) -> dict[str, Any]:
        return {"topics": list(self.topics), "genre": self.genre}


_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def parse_label(text: str) -> Label | None:
    """The label in a model's raw output, or None when it does not pass the schema.

    A single surrounding code fence is tolerated; anything else around the JSON is not.
    """
    stripped = text.strip()
    fenced = _FENCE.match(stripped)
    if fenced:
        stripped = fenced.group(1)
    try:
        data = json.loads(stripped)
    except ValueError:
        return None
    return label_from_data(data)


def label_from_data(data: Any) -> Label | None:
    """A Label from parsed JSON, or None when it breaks the schema."""
    if not isinstance(data, dict) or set(data) != {"topics", "genre"}:
        return None
    topics, genre = data["topics"], data["genre"]
    if not isinstance(topics, list) or not 1 <= len(topics) <= MAX_TOPICS:
        return None
    if not all(isinstance(t, str) and t in TOPICS for t in topics) or len(set(topics)) != len(
        topics
    ):
        return None
    if not isinstance(genre, str) or genre not in GENRES:
        return None
    return Label(topics=tuple(topics), genre=genre)


def _defang(text: str) -> str:
    """Stop untrusted text closing the fence: `</` becomes `< /`."""
    return text.replace("</", "< /")


def render_input(record: dict[str, Any]) -> str:
    """The description block both models see. Free text is untrusted data, fenced as such."""
    description = _defang(str(record.get("description", ""))[:MAX_DESCRIPTION_CHARS])
    return (
        "<programme>\n"
        f"channel: {_defang(str(record.get('channel', '')))}\n"
        f"series: {_defang(str(record.get('series', '')))}\n"
        f"title: {_defang(str(record.get('title', '')))}\n"
        f"<description>\n{description}\n</description>\n"
        "</programme>"
    )


def taxonomy_text() -> str:
    """The taxonomy as the prompts list it."""
    topics = "\n".join(f"- {k}: {v}" for k, v in TOPICS.items())
    genres = "\n".join(f"- {k}: {v}" for k, v in GENRES.items())
    return f"Topics:\n{topics}\n\nGenres:\n{genres}"


def render_prompt(name: str) -> str:
    """A prompt file with `{{taxonomy}}` and `{{schema}}` filled in."""
    text = (PROMPTS / name).read_text(encoding="utf-8")
    return text.replace("{{taxonomy}}", taxonomy_text()).replace(
        "{{schema}}", json.dumps(json_schema(), indent=2)
    )


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    path.write_text(body, encoding="utf-8", newline="\n")
