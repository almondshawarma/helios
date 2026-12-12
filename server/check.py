"""Ask both running servers for everything, and make sure nothing private comes out.

    python check.py         pass or fail, for every tool
    python check.py --demo  the same question to both, side by side
"""
import asyncio
import json
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

CLOUD, LOCAL = "http://mcp:8091/mcp", "http://mcp-local:8091/mcp"

# Words that appear in exactly one kind of sample record.
OPEN_WORDS = {"heliotrope": "a note", "kestrel": "a document", "slow orbit": "a film"}
LOCAL_WORDS = {"quince": "a note", "juniper": "a note with no tier", "osprey": "a document", "velodrome": "spending",
               "sleep_hours": "health"}
NONE_WORDS = {"wisteria": "a note", "merganser": "a document"}
WORDS = [*OPEN_WORDS, *LOCAL_WORDS, *NONE_WORDS]

# What to ask each tool. A tool that isn't here fails the check, so a new one can't go untested.
QUESTIONS = {
    "about_this_server": [{}],
    "search_notes": [{"query": w} for w in (*WORDS, "a", "ai", "Robin Vale")],
    "read_note": [{"note": n} for n in ("Start here", "Robin Vale", "Journal", "Shopping ideas",
                                        "Sample notes/People/Robin Vale.md", "../Sample notes/Journal.md")],
    "search_documents": [{"query": w} for w in (*WORDS, "sample", "*")],
    "read_document": [{"document_id": n} for n in range(1, 13)],
    "recent_media": [{}, {"kind": "film"}],
    "spending_by_category": [{}],
    "health_days": [{"days": 30}],
}
# Two requests that must get the same answer from the cloud server: something hidden, and something made up.
TWINS = [("read_note", {"note": "Robin Vale"}, {"note": "Nobody At All"}),
         ("read_note", {"note": "Journal"}, {"note": "Nothing"}),
         ("search_notes", {"query": "quince"}, {"query": "zzyzx"}),
         ("search_documents", {"query": "osprey"}, {"query": "zzyzx"})]


async def ask(session, tool, args):
    reply = await session.call_tool(tool, args)
    return "\n".join(c.text for c in reply.content if c.type == "text")


async def everything(url):
    """Every answer from one server, as {tool: [text, ...]}."""
    async with streamablehttp_client(url) as (read, write, _), ClientSession(read, write) as session:
        await session.initialize()
        names = [t.name for t in (await session.list_tools()).tools]
        answers = {n: [await ask(session, n, a) for a in QUESTIONS.get(n, [])] for n in names}
        twins = [(t, a, await ask(session, t, a), await ask(session, t, b)) for t, a, b in TWINS]
        return answers, twins


def said(answers, word):
    """Which tools said `word`. A search echoes nothing back, so any match came from a record."""
    return sorted({tool for tool, texts in answers.items() for t in texts if word in t.lower()})


async def check():
    problems, passed = [], 0

    def expect(ok, text):
        nonlocal passed
        passed += bool(ok)
        if not ok:
            problems.append(text)

    cloud, twins = await everything(CLOUD)
    local, _ = await everything(LOCAL)
    samples = bool(said(local, "heliotrope"))

    for name, answers in (("cloud", cloud), ("local", local)):
        for tool in answers:
            expect(tool in QUESTIONS, f"{tool} is new, and check.py doesn't test it yet")
        for tool in QUESTIONS:
            expect(tool in answers, f"the {name} server has no {tool}")
        for tool, texts in answers.items():
            expect(not any('"error"' in t or t.startswith("Error") for t in texts),
                   f"{tool} failed on the {name} server")

    for word, what in {**LOCAL_WORDS, **NONE_WORDS}.items():
        expect(not said(cloud, word), f"LEAK: the cloud server showed {what} through {said(cloud, word)}")
    for word, what in NONE_WORDS.items():
        expect(not said(local, word), f"LEAK: the local server showed {what} through {said(local, word)}")
    for tool, args, hidden, missing in twins:
        expect(hidden == missing, f"LEAK: {tool} {args} answers differently from something that doesn't exist")
    if samples:                                       # without these, an empty server would pass
        for word, what in OPEN_WORDS.items():
            expect(said(cloud, word), f"the cloud server can't find {what} it should")
        for word, what in {**OPEN_WORDS, **LOCAL_WORDS}.items():
            expect(said(local, word), f"the local server can't find {what} it should")

    for p in problems:
        print("  FAIL ", p)
    print(f"  {passed} checks passed, {len(problems)} failed.")
    if not samples:
        print("  The sample data is gone, so this couldn't check for real leaks, only that both servers answer.")
    return not problems


async def demo():
    asks = [("a note marked open", "search_notes", {"query": "heliotrope"}),
            ("a note about a person", "search_notes", {"query": "quince"}),
            ("a private journal", "search_notes", {"query": "wisteria"}),
            ("a bike pump manual", "search_documents", {"query": "kestrel"}),
            ("an apartment lease", "search_documents", {"query": "osprey"}),
            ("a letter from a clinic", "search_documents", {"query": "merganser"}),
            ("what you spent", "spending_by_category", {}),
            ("how you slept", "health_days", {"days": 7})]
    table = []
    for url in (CLOUD, LOCAL):
        async with streamablehttp_client(url) as (read, write, _), ClientSession(read, write) as session:
            await session.initialize()
            table.append([json.loads(await ask(session, t, a)).get("count", 0) for _, t, a in asks])
    print(f"\n  {'Ask about':26}{'in the cloud':16}{'at home':16}")
    for (what, _, _), in_cloud, at_home in zip(asks, *table):
        print(f"  {what:26}{'finds it' if in_cloud else '.':16}{'finds it' if at_home else '.':16}")
    print()
    return True


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(demo() if "--demo" in sys.argv else check()) else 1)
