"""The `mediathek` command: wiring and presentation only."""

import argparse
import sys

from pydantic import ValidationError

from mediathek.config import Settings, load_settings
from mediathek.tracing import tracing_enabled

NOT_IMPLEMENTED = "not implemented yet: the assistant arrives with the later intents"


def _show_settings(settings: Settings) -> None:
    for name in Settings.model_fields:
        value = getattr(settings, name)
        if name.endswith(("_key",)):
            print(f"{name}: {'set' if value is not None else 'unset'}")
        else:
            print(f"{name}: {value}")
    print(f"tracing: {'on' if tracing_enabled(settings) else 'off'}")


def _config() -> int:
    try:
        settings = load_settings()
    except ValidationError as error:
        for item in error.errors():
            field = ".".join(str(part) for part in item["loc"])
            print(f"invalid setting {field}: {item['msg']}", file=sys.stderr)
        return 1
    _show_settings(settings)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mediathek")
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask", help="answer a research question (not implemented yet)")
    ask.add_argument("question")
    commands.add_parser("config", help="show the effective settings")
    args = parser.parse_args(argv)
    if args.command == "ask":
        print(NOT_IMPLEMENTED, file=sys.stderr)
        return 2
    return _config()


if __name__ == "__main__":
    sys.exit(main())
