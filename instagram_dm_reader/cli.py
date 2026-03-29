"""Instagram DM Reader CLI."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .reader import Conversation, load_from_directory, load_from_zip


def _print_conversation(conv: Conversation, show_messages: bool, limit: int | None) -> None:
    print("=" * 60)
    print(conv)
    print("=" * 60)
    if show_messages:
        msgs = conv.messages if limit is None else conv.messages[-limit:]
        for msg in msgs:
            print(msg)
        print()


def _list_conversations(convs: list[Conversation]) -> None:
    for i, conv in enumerate(convs, 1):
        print(f"{i:>3}. {conv.title} ({len(conv.messages)} messages, {len(conv.participants)} participants)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="instagram-dm-reader",
        description="Read Instagram direct message exports.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # list command
    list_cmd = subparsers.add_parser("list", help="List all conversations")
    list_cmd.add_argument("source", help="Path to inbox directory or export ZIP file")

    # read command
    read_cmd = subparsers.add_parser("read", help="Read messages from a conversation")
    read_cmd.add_argument("source", help="Path to inbox directory or export ZIP file")
    read_cmd.add_argument(
        "conversation",
        nargs="?",
        help="Conversation title or 1-based index (omit to pick interactively)",
    )
    read_cmd.add_argument(
        "-n", "--last",
        type=int,
        metavar="N",
        default=None,
        help="Show only the last N messages",
    )

    return parser


def _load_all(source: str) -> list[Conversation]:
    path = Path(source)
    if not path.exists():
        print(f"Error: path does not exist: {source}", file=sys.stderr)
        sys.exit(1)

    if path.is_file() and path.suffix == ".zip":
        return list(load_from_zip(path))
    elif path.is_dir():
        # Accept either the inbox dir directly or its parent
        inbox = path / "inbox"
        target = inbox if inbox.is_dir() else path
        return list(load_from_directory(target))
    else:
        print(f"Error: unsupported source: {source}", file=sys.stderr)
        sys.exit(1)


def _select_conversation(convs: list[Conversation], query: str | None) -> Conversation:
    if query is None:
        _list_conversations(convs)
        try:
            raw = input("\nEnter number or title: ").strip()
        except (EOFError, KeyboardInterrupt):
            sys.exit(0)
        query = raw

    # Try numeric index
    try:
        idx = int(query) - 1
        if 0 <= idx < len(convs):
            return convs[idx]
    except ValueError:
        pass

    # Try title substring match (case-insensitive)
    q = query.lower()
    matches = [c for c in convs if q in c.title.lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(f"Ambiguous query '{query}'. Matches:", file=sys.stderr)
        for m in matches:
            print(f"  - {m.title}", file=sys.stderr)
        sys.exit(1)

    print(f"No conversation found for '{query}'.", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    convs = _load_all(args.source)
    if not convs:
        print("No conversations found.", file=sys.stderr)
        sys.exit(1)

    if args.command == "list":
        _list_conversations(convs)

    elif args.command == "read":
        conv = _select_conversation(convs, args.conversation)
        _print_conversation(conv, show_messages=True, limit=args.last)


if __name__ == "__main__":
    main()
