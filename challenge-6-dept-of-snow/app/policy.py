"""Retrieve ADS procedures from the Agent Search data store that indexes them."""
import os
import re
import sqlite3
from pathlib import Path, PurePosixPath

import google.auth
from google.auth.transport.requests import AuthorizedSession
from google.cloud import storage

SEARCH = "https://discoveryengine.googleapis.com/v1/{store}/servingConfigs/default_search:search"
PACKAGED = Path(__file__).with_name("policies")
POLICY_ID = re.compile(r"\b[A-Z]+-[0-9]+\b")


def read_object(link: str) -> str | None:
    """Return the indexed procedure text from the Cloud Storage object behind a result."""
    match = re.fullmatch(r"gs://([^/]+)/(.+)", link)
    if not match:
        return None
    try:
        blob = storage.Client().bucket(match.group(1)).blob(match.group(2))
        return blob.download_as_text(timeout=15).strip() or None
    except Exception:  # fall back to the snippet Agent Search returned
        return None


def search_store(store: str, query: str) -> list[dict]:
    """Rank procedures with Agent Search and return each match with its source ID."""
    credentials, project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    with AuthorizedSession(credentials) as session:
        response = session.post(
            SEARCH.format(store=store),
            headers={"X-Goog-User-Project": os.environ.get("GOOGLE_CLOUD_PROJECT") or project},
            json={"query": query, "pageSize": 5,
                  "contentSearchSpec": {"snippetSpec": {"returnSnippet": True}}}, timeout=20)
        response.raise_for_status()
    passages = []
    for result in response.json().get("results", []):
        data = result.get("document", {}).get("derivedStructData", {})
        link = data.get("link", "")
        snippets = " ".join(s.get("snippet", "") for s in data.get("snippets", []))
        text = read_object(link) or re.sub(r"<[^>]+>|&[a-z#0-9]+;", " ", snippets).strip()
        if link and text:
            passages.append({"source": PurePosixPath(link).stem.upper(), "text": text})
    return passages


def search_packaged(query: str) -> list[dict]:
    """Offline index over the packaged copies, for tests and runs without a data store."""
    terms = set(re.findall(r"[a-z0-9]+", query.lower())) - {
        "the", "for", "a", "to", "in", "of", "and", "is", "what", "how", "policy", "procedure"
    }
    if not terms:
        return []
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE policies USING fts5(id UNINDEXED, passage, tokenize='porter')")
        db.executemany("INSERT INTO policies VALUES (?, ?)", [
            (p.stem, p.read_text().strip()) for p in sorted(PACKAGED.glob("*.md"))
        ])
        rows = db.execute(
            "SELECT id, passage FROM policies WHERE policies MATCH ? ORDER BY rank LIMIT 5",
            (" OR ".join(f'"{term}"' for term in sorted(terms)),),
        ).fetchall()
    return [{"source": key, "text": passage} for key, passage in rows]


def search_policy(query: str) -> dict:
    """Retrieve ADS procedures. Pass a procedure ID such as OPS-01, or dispatch, closure or bulletin terms."""
    store = os.environ.get("ADS_POLICY_DATASTORE")
    try:
        passages = search_store(store, query) if store else search_packaged(query)
    except Exception:  # credential, network or service failure
        return {"passages": [], "available": False,
                "error": "The procedure data store could not be searched. No procedure was verified."}
    # A procedure ID anywhere in the question selects that procedure alone.
    mentioned = {m.group() for m in POLICY_ID.finditer(query.upper())}
    named = [p for p in passages if p["source"] in mentioned]
    if named:
        return {"passages": named}
    if POLICY_ID.fullmatch(query.strip().upper()):
        return {"passages": []}
    return {"passages": passages[:2]}
