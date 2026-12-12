import pytest

import tiers
from tiers import Policy, Record


def note(frontmatter):
    return f"---\n{frontmatter}\n---\n# Title\nbody\n"


@pytest.mark.parametrize("text, tier", [
    (note("ai: open"), "open"),
    (note("ai: local"), "local"),
    (note("ai: none"), "none"),
    (note("title: x\nai: open\ntags: [a]"), "open"),
    (note('ai: "local"'), "local"),
    (note("AI: LOCAL  # only at home"), "local"),
    ("\ufeff" + note("ai: none"), "none"),
    (note("ai: none").replace("\n", "\r\n"), "none"),
    (note("ai: open").replace("\n", "\r\n"), "open"),
    # Confusing ones get the strictest reading.
    (note("ai: locla"), "none"),
    (note("ai:"), "none"),
    (note("ai: [open, local]"), "local"),
    (note("ai: open none"), "none"),
    (note("ai:\n  - open\n  - local"), "local"),
    (note("ai:\ntags: [a]"), "none"),
    (note("ai: open\nai: none"), "none"),
    (note("meta:\n  ai: open\nai: none"), "none"),
    ("---\nai: open\nthe frontmatter never ends", "none"),
])
def test_a_note_with_a_tier(text, tier):
    for default in ("open", "local", "none"):          # what the note says always wins
        assert tiers.of_note(text, default) == tier


@pytest.mark.parametrize("text", ["", "# Title\nbody", note("title: x"), note("aim: open"), "text\n---\nai: open\n---\n",
                                  "---\nno end and no tier"])
def test_a_note_with_no_tier(text):
    assert tiers.of_note(text, "local") == "local"
    assert tiers.of_note(text, "open") == "open"


def test_folders():
    rules = tiers.folder_rules("People=local, Journal=none, Oops, Typo=opne")
    assert tiers.of_folder("People/Robin.md", rules) == "local"
    assert tiers.of_folder("a/people/b/Robin.md", rules) == "local"
    assert tiers.of_folder("People/Journal/x.md", rules) == "none"
    assert tiers.of_folder("Oops/x.md", rules) == "none"
    assert tiers.of_folder("Typo/x.md", rules) == "none"
    assert tiers.of_folder("People.md", rules) == "open"
    assert tiers.of_folder("x.md", {}) == "open"


def test_tags():
    assert tiers.of_tags(["ai-open", "bills"], "local") == "open"
    assert tiers.of_tags(["ai-open", "ai-none"], "local") == "none"
    assert tiers.of_tags(["AI-Local"], "open") == "local"
    assert tiers.of_tags(["ai-opne"], "open") == "none"
    assert tiers.of_tags(["bills"], "local") == "local"


def test_a_server_with_no_setting_shows_only_open():
    for text in (None, "", "  ", ","):
        assert Policy.from_text(text).visible == {"open"}


@pytest.mark.parametrize("text", ["none", "open,none", "opne", "all", "*"])
def test_a_server_refuses_a_setting_it_shouldnt_have(text):
    with pytest.raises(SystemExit):
        Policy.from_text(text)


def test_a_record_needs_a_real_tier():
    with pytest.raises(ValueError):
        Record("public", {})
