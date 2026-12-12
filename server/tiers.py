"""Who may see what.

    open   any AI model, including one in the cloud
    local  only a model running on this machine
    none   no AI model at all
"""
import re
from dataclasses import dataclass

STRICTNESS = {"open": 0, "local": 1, "none": 2}


def parse(value):
    """One tier from text someone typed. Anything unrecognized counts as `none`."""
    value = str(value).strip().strip("'\"").strip().lower()
    return value if value in STRICTNESS else "none"


def strictest(*tiers):
    return max(tiers, key=STRICTNESS.__getitem__)


@dataclass(frozen=True)
class Record:
    """One thing a tool found, and who may see it."""
    tier: str
    data: dict

    def __post_init__(self):
        if self.tier not in STRICTNESS:
            raise ValueError("a record needs a tier")


@dataclass(frozen=True)
class Policy:
    """Which tiers one server may show."""
    visible: frozenset

    @classmethod
    def from_text(cls, text):
        names = {t.strip().lower() for t in (text or "").split(",") if t.strip()} or {"open"}
        if not names <= {"open", "local"}:
            raise SystemExit(f"HELIOS_VISIBLE_TIERS may only hold open and local, not {sorted(names)}")
        return cls(frozenset(names))

    def allows(self, tier):
        return tier in self.visible


_KEY = re.compile(r"^[ \t]*['\"]?ai['\"]?[ \t]*:[ \t]*(.*)$", re.I)
_ITEM = re.compile(r"^[ \t]*-[ \t]+(.*)$")


def of_note(text, default):
    """The tier of a Markdown note, from the `ai:` line in its frontmatter.

    When the line is confusing, the note gets the strictest reading: two `ai:` lines, a list of tiers, a typo,
    or frontmatter that never ends.
    """
    lines = text.lstrip("﻿ \t\r\n").replace("﻿", "").splitlines()
    if not lines or lines[0].rstrip() != "---":
        return default
    end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() in ("---", "...")), None)
    block = lines[1:end]                      # everything, when it never ends

    found = []
    for i, line in enumerate(block):
        match = _KEY.match(line)
        if not match:
            continue
        value = match.group(1).split("#", 1)[0].strip()
        if value:
            found += [parse(v) for v in re.split(r"[,\s]+", value.strip("[]")) if v] or ["none"]
            continue
        items = []                            # "ai:" with a list on the lines below it
        for below in block[i + 1:]:
            item = _ITEM.match(below)
            if not item:
                break
            items.append(parse(item.group(1).split("#", 1)[0]))
        found += items or ["none"]

    if end is None and found:
        return "none"
    return strictest(*found) if found else default


def of_folder(path, rules):
    """The tier a folder rule gives a note, or `open` when no rule covers it. rules: {"people": "local"}"""
    folders = [p.casefold() for p in path.replace("\\", "/").split("/")[:-1]]
    return strictest("open", *(tier for name, tier in rules.items() if name in folders))


def folder_rules(text):
    """'People=local, Journal=none' as a dict."""
    rules = {}
    for part in (text or "").split(","):
        name, sep, tier = part.partition("=")
        if name.strip():
            rules[name.strip().casefold()] = parse(tier) if sep else "none"
    return rules


def of_tags(tags, default):
    """The tier of a Paperless document, from tags named ai-open, ai-local and ai-none."""
    found = [parse(t[3:]) for t in tags if t and t.lower().startswith("ai-")]
    return strictest(*found) if found else default
