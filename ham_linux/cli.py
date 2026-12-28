import argparse
import json
import os
import sys

from .actions import execute
from .planner import plan


def process(text: str, output=None) -> bool:
    emit = output or print
    emit(f"You: {text}")
    try:
        actions = plan(text)
    except (RuntimeError, ValueError, json.JSONDecodeError) as error:
        emit(f"Error: {error}")
        return False

    results = execute(actions)
    for result in results:
        emit(("OK" if result.ok else "FAIL") + ": " + result.message)
    return all(result.ok for result in results)


def main() -> None:
    parser = argparse.ArgumentParser(prog="ham")
    subcommands = parser.add_subparsers(dest="command")
    subcommands.required = False

    text_command = subcommands.add_parser("text")
    text_command.add_argument("prompt", nargs="+")

    listen = subcommands.add_parser("listen")
    listen.add_argument("--seconds", type=float, default=5)
    listen.add_argument("--model", default=os.getenv("HAM_VOSK_MODEL", os.path.expanduser("~/.cache/vosk-model")))

    subcommands.add_parser("desktop")

    args = parser.parse_args()
    if args.command is None:
        from .desktop import run
        run()
        return
    if args.command == "text":
        raise SystemExit(0 if process(" ".join(args.prompt)) else 1)
    if args.command == "listen":
        try:
            from .voice import listen_once
            text_value = listen_once(args.model, args.seconds)
        except Exception as error:
            print(f"Voice error: {error}", file=sys.stderr)
            raise SystemExit(1)
        if not text_value:
            print("No speech detected")
            raise SystemExit(1)
        raise SystemExit(0 if process(text_value) else 1)
    if args.command == "desktop":
        from .desktop import run
        run()


if __name__ == "__main__":
    main()
