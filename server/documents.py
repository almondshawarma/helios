"""Documents: scans and PDFs in Paperless-ngx."""
import json
import urllib.error
import urllib.parse
import urllib.request

import settings
import tiers
from tiers import Record

_token = None


def _call(path, data=None, headers=None):
    request = urllib.request.Request(settings.PAPERLESS_URL + path, data=data, headers={
        "Accept": "application/json; version=10", **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)


def login():
    """A token for Paperless, asked for once."""
    global _token
    if _token is None:
        body = json.dumps({"username": settings.PAPERLESS_USER, "password": settings.PAPERLESS_PASSWORD}).encode()
        _token = _call("/api/token/", body, {"Content-Type": "application/json"})["token"]
    return {"Authorization": f"Token {_token}"}


def _get(path):
    return _call(path, headers=login())


def _pages(path):
    """Every result of a Paperless list, one page at a time."""
    while path:
        page = _get(path)
        yield from page["results"]
        following = page.get("next")
        path = following[following.index("/api/"):] if following else None


def _tag_names():
    return {tag["id"]: tag["name"] for tag in _pages("/api/tags/?page_size=100")}


def _tier(document, names):
    # A tag that was added a moment ago might not be in `names` yet. Treat it as private.
    return tiers.of_tags([names.get(t, "ai-unknown") for t in document["tags"]], settings.DEFAULT_TIER)


def search_documents(query: str):
    """Search scanned documents and PDFs. Use read_document for the full text of one."""
    names = _tag_names()
    q = urllib.parse.urlencode({"query": query, "page_size": 50})
    for d in _pages(f"/api/documents/?{q}"):
        yield Record(_tier(d, names), {"id": d["id"], "title": d["title"], "date": d["created"]})


def read_document(document_id: int):
    """The text of one document, by its id."""
    names = _tag_names()
    try:
        d = _get(f"/api/documents/{int(document_id)}/")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return
        raise
    yield Record(_tier(d, names), {"id": d["id"], "title": d["title"], "date": d["created"],
                                   "text": (d.get("content") or "")[:20000]})
