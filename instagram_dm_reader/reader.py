"""Parse Instagram data export DM files."""

import json
import os
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterator


@dataclass
class Message:
    sender: str
    timestamp: datetime
    text: str | None = None
    media: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        parts = [f"[{ts}] {self.sender}: "]
        if self.text:
            parts.append(self.text)
        if self.media:
            parts.append(f"<{len(self.media)} media file(s)>")
        return "".join(parts)


@dataclass
class Conversation:
    title: str
    participants: list[str]
    messages: list[Message]

    def __str__(self) -> str:
        lines = [
            f"Conversation: {self.title}",
            f"Participants: {', '.join(self.participants)}",
            f"Messages: {len(self.messages)}",
        ]
        return "\n".join(lines)


def _fix_encoding(text: str) -> str:
    """Instagram exports text as latin-1 encoded UTF-8 bytes. Fix it."""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def _parse_message(raw: dict) -> Message:
    text = raw.get("content")
    if text:
        text = _fix_encoding(text)

    media_keys = ("photos", "videos", "audio_files", "gifs", "files")
    media = []
    for key in media_keys:
        for item in raw.get(key, []):
            uri = item.get("uri", "")
            if uri:
                media.append(uri)

    return Message(
        sender=_fix_encoding(raw.get("sender_name", "Unknown")),
        timestamp=datetime.fromtimestamp(raw["timestamp_ms"] / 1000),
        text=text,
        media=media,
    )


def _load_json_file(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _parse_conversation_files(json_files: list) -> Conversation:
    """Merge multiple message_N.json files for a single conversation."""
    all_messages: list[Message] = []
    title = ""
    participants: list[str] = []

    for data in json_files:
        if not title:
            title = _fix_encoding(data.get("title", "Unknown"))
        if not participants:
            participants = [
                _fix_encoding(p["name"])
                for p in data.get("participants", [])
            ]
        for raw_msg in data.get("messages", []):
            all_messages.append(_parse_message(raw_msg))

    all_messages.sort(key=lambda m: m.timestamp)
    return Conversation(title=title, participants=participants, messages=all_messages)


def load_from_directory(inbox_dir: str | Path) -> Iterator[Conversation]:
    """Yield Conversation objects from an Instagram inbox directory."""
    inbox_dir = Path(inbox_dir)
    if not inbox_dir.is_dir():
        raise ValueError(f"Not a directory: {inbox_dir}")

    for thread_dir in sorted(inbox_dir.iterdir()):
        if not thread_dir.is_dir():
            continue
        json_files = sorted(thread_dir.glob("message_*.json"))
        if not json_files:
            continue
        data_list = [_load_json_file(f) for f in json_files]
        yield _parse_conversation_files(data_list)


def load_from_zip(zip_path: str | Path) -> Iterator[Conversation]:
    """Yield Conversation objects from an Instagram data export ZIP file."""
    zip_path = Path(zip_path)
    thread_data: dict[str, list[dict]] = {}

    with zipfile.ZipFile(zip_path, "r") as zf:
        for name in zf.namelist():
            parts = Path(name).parts
            # Expect paths like: your_instagram_activity/messages/inbox/<thread>/message_N.json
            try:
                inbox_idx = parts.index("inbox")
            except ValueError:
                continue
            if len(parts) < inbox_idx + 3:
                continue
            thread_name = parts[inbox_idx + 1]
            filename = parts[-1]
            if not filename.startswith("message_") or not filename.endswith(".json"):
                continue
            with zf.open(name) as f:
                data = json.load(f)
            thread_data.setdefault(thread_name, []).append(data)

    for thread_name in sorted(thread_data):
        yield _parse_conversation_files(thread_data[thread_name])
