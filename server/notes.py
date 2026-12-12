"""Notes: a folder of Markdown files, such as an Obsidian vault."""
import os
import re
from pathlib import Path

import settings
import tiers
from tiers import Record

_FRONTMATTER = re.compile(r"\A---\s*\n.*?\n(?:---|\.\.\.)\s*\n", re.S)


def _all():
    """Every note as (path, text, tier)."""
    root = Path(settings.NOTES).resolve()
    for file in sorted(root.rglob("*.md")):
        if any(part.startswith(".") for part in file.relative_to(root).parts):
            continue                                  # .obsidian, .trash and friends
        if not file.resolve().is_relative_to(root):
            continue                                  # a link that points outside the folder
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        path = file.relative_to(root).as_posix()
        tier = tiers.strictest(tiers.of_note(text, settings.DEFAULT_TIER),
                               tiers.of_folder(path, settings.FOLDER_TIERS))
        yield path, _FRONTMATTER.sub("", text.lstrip("﻿"), count=1).strip(), tier


def _title(path):
    return os.path.splitext(os.path.basename(path))[0]


def search_notes(query: str):
    """Find notes containing every word in `query`. Use read_note for the full text of one."""
    words = query.lower().split()
    hits = []
    for path, body, tier in _all():
        text = (path + "\n" + body).lower()
        if not words or not all(w in text for w in words):
            continue
        at = max(body.lower().find(words[0]), 0)
        snippet = " ".join(body[max(0, at - 80):at + 200].split())
        score = sum(text.count(w) for w in words) + 100 * (query.lower() in _title(path).lower())
        hits.append((score, Record(tier, {"path": path, "title": _title(path), "snippet": snippet})))
    hits.sort(key=lambda hit: -hit[0])
    return [record for _, record in hits]


def read_note(note: str):
    """The full text of one note, by its title or its path."""
    wanted = note.strip().strip("[]").removesuffix(".md").casefold()
    for path, body, tier in _all():
        if wanted in (path.removesuffix(".md").casefold(), _title(path).casefold()):
            yield Record(tier, {"path": path, "title": _title(path), "text": body})
