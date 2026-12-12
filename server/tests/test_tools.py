"""Every real tool, over made-up data, behind both kinds of server."""
import json
import sqlite3
import urllib.error

import pytest

import documents
import gate
import health
import ledger
import notes
import server
import settings
from check import LOCAL_WORDS, NONE_WORDS, OPEN_WORDS, QUESTIONS, TWINS
from tiers import Policy

CLOUD, HOME = Policy.from_text("open"), Policy.from_text("open,local")

DOCUMENTS = {1: ("kestrel valve", [10]), 2: ("Osprey Court", [11]), 3: ("Merganser Clinic", [12]),
             4: ("merganser, tag too new to know", [99]), 5: ("osprey, untagged", [])}


def paperless(path):
    def shape(i):
        return {"id": i, "title": DOCUMENTS[i][0], "created": "2026-01-01", "tags": DOCUMENTS[i][1],
                "content": DOCUMENTS[i][0]}
    if path.startswith("/api/tags/"):
        return {"results": [{"id": 10, "name": "ai-open"}, {"id": 11, "name": "ai-local"}, {"id": 12, "name": "ai-none"}]}
    if path.startswith("/api/documents/?"):            # the worst case: a search that returns everything
        return {"results": [shape(i) for i in DOCUMENTS], "next": None}
    i = int(path.rstrip("/").split("/")[-1])
    if i not in DOCUMENTS:
        raise urllib.error.HTTPError(path, 404, "Not Found", None, None)
    return shape(i)


@pytest.fixture(autouse=True)
def house(tmp_path, monkeypatch):
    def write(path, text):
        file = tmp_path / "notes" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    write("Start here.md", "---\nai: open\n---\nheliotrope")
    write("People/Robin Vale.md", "---\nai: local\n---\nquince")
    write("Journal.md", "---\nai: none\n---\nwisteria")
    write("Shopping ideas.md", "juniper")
    write("Diary/Open by mistake.md", "---\nai: open\n---\nwisteria")
    write(".trash/Old.md", "---\nai: open\n---\nwisteria")

    with sqlite3.connect(tmp_path / "helios.db") as db:
        db.executescript(ledger.SCHEMA)
        db.execute("INSERT INTO media VALUES ('1','2026-01-01','film','Slow Orbit','x',3,'t')")
        db.execute("INSERT INTO expenses VALUES ('1','2026-01-01','x',5,'velodrome tickets','t')")
    db.close()

    monkeypatch.setattr(settings, "NOTES", str(tmp_path / "notes"))
    monkeypatch.setattr(settings, "LEDGER", str(tmp_path / "helios.db"))
    monkeypatch.setattr(settings, "FOLDER_TIERS", {"diary": "none"})
    monkeypatch.setattr(documents, "_get", paperless)
    monkeypatch.setattr(health, "_query", lambda flux: ",result,table,_time,sleep_hours\n,,0,2026-01-01T12:00:00Z,7.5\n")
    return write


def ask(policy, tool, args):
    return json.dumps(gate.guard(policy, tool)(**args))


def everything(policy):
    return "\n".join(ask(policy, t, a) for t in server.TOOLS for a in QUESTIONS[t.__name__]).lower()


def test_every_tool_is_asked_something():
    assert {t.__name__ for t in server.TOOLS} == set(QUESTIONS)


def test_the_cloud_sees_open_things_and_nothing_else():
    heard = everything(CLOUD)
    assert [w for w in OPEN_WORDS if w not in heard] == []
    assert [w for w in (*LOCAL_WORDS, *NONE_WORDS) if w in heard] == []


def test_home_sees_local_things_too():
    heard = everything(HOME)
    assert [w for w in (*OPEN_WORDS, *LOCAL_WORDS) if w not in heard] == []
    assert [w for w in NONE_WORDS if w in heard] == []


def test_nothing_fails():
    assert "error" not in everything(CLOUD) + everything(HOME)


@pytest.mark.parametrize("tool, hidden, missing", [t for t in TWINS if t[0] != "search_documents"])
def test_hidden_notes_look_missing(tool, hidden, missing):
    fn = next(t for t in server.TOOLS if t.__name__ == tool)
    assert ask(CLOUD, fn, hidden) == ask(CLOUD, fn, missing)


def test_hidden_documents_look_missing():
    for hidden in (2, 3, 4, 5):
        assert ask(CLOUD, documents.read_document, {"document_id": hidden}) == \
               ask(CLOUD, documents.read_document, {"document_id": 404})


def test_notes_stay_inside_their_folder(tmp_path):
    (tmp_path / "secret.md").write_text("---\nai: open\n---\noutside")
    for path in ("../secret", "../secret.md", str(tmp_path / "secret.md"), "..\\secret"):
        assert ask(HOME, notes.read_note, {"note": path}) == '{"count": 0, "results": []}'


def test_the_owner_can_close_a_whole_kind_of_data(monkeypatch):
    for setting in ("MEDIA_TIER", "EXPENSES_TIER", "HEALTH_TIER"):
        monkeypatch.setattr(settings, setting, "none")
    heard = everything(HOME)
    assert [w for w in ("slow orbit", "velodrome", "sleep_hours") if w in heard] == []


def test_the_server_starts_with_every_tool():
    import asyncio
    tools = asyncio.run(server.build().list_tools())
    assert {t.name for t in tools} == set(QUESTIONS)
    assert all(t.description for t in tools)
    search = next(t for t in tools if t.name == "search_notes")
    assert list(search.inputSchema["properties"]) == ["query"]
