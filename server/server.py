"""Helios: one Model Context Protocol server over everything in the house.

It runs twice from the same code. The cloud-facing copy shows only `open` records. The local copy also shows `local`
ones, and has no port outside Docker, so only a model on this machine can reach it.
"""
import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

import documents
import gate
import health
import ledger
import notes
from tiers import Policy, Record

POLICY = Policy.from_text(os.environ.get("HELIOS_VISIBLE_TIERS"))


def about_this_server():
    """What this server can look through, and which tiers of data it may show."""
    yield Record("open", {
        "searches": ["notes", "documents", "media", "spending", "health"],
        "shows": sorted(POLICY.visible),
        "note": "An empty answer can mean there's nothing there, or that it's private. This server won't say which."})


# To add a tool: write a function that yields Records, list it here, and give it a line in check.py.
TOOLS = [
    about_this_server,
    notes.search_notes, notes.read_note,
    documents.search_documents, documents.read_document,
    ledger.recent_media, ledger.spending_by_category,
    health.health_days,
]


def build():
    # Only answer to names we expect, so a web page can't reach this server through your browser.
    names = ["localhost", "127.0.0.1", "mcp", "mcp-local"]
    names += [n.strip() for n in os.environ.get("HELIOS_HOSTS", "").split(",") if n.strip()]
    server = FastMCP(
        "helios", host="0.0.0.0", port=8091, stateless_http=True,
        instructions="The owner's own notes, documents, media, spending and health, kept on their own machine. "
                     "Search first, then read. Some records are private and won't appear.",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[h for n in names for h in (n, f"{n}:*")],
            allowed_origins=[f"http://{n}:*" for n in names]))
    for tool in TOOLS:
        gate.add_tool(server, POLICY, tool)
    return server


if __name__ == "__main__":
    build().run(transport="streamable-http")
