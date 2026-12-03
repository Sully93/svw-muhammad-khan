"""Retrieve the most relevant policy passages from the packaged exercise corpus."""
import re
import sqlite3
from pathlib import Path


def search_policy(query: str) -> dict:
    """Retrieve one ADS procedure by its exact ID, or search using dispatch, closure or bulletin terms."""
    policy_dir = Path(__file__).with_name("policies")
    policy_id = query.strip().upper()
    if re.fullmatch(r"[A-Z]+-[0-9]+", policy_id):
        path = policy_dir / f"{policy_id}.md"
        if not path.is_file():
            return {"passages": []}
        return {"passages": [{"source": policy_id, "text": path.read_text().strip()}]}
    terms = set(re.findall(r"[a-z0-9]+", query.lower())) - {
        "the", "for", "a", "to", "in", "of", "and", "is", "what", "how", "policy", "procedure"
    }
    if not terms:
        return {"passages": []}
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE policies USING fts5(id UNINDEXED, passage, tokenize='porter')")
        db.executemany("INSERT INTO policies VALUES (?, ?)", [
            (p.stem, p.read_text().strip()) for p in sorted(policy_dir.glob("*.md"))
        ])
        rows = db.execute(
            "SELECT id, passage FROM policies WHERE policies MATCH ? ORDER BY rank LIMIT 2",
            (" OR ".join(f'"{term}"' for term in sorted(terms)),),
        ).fetchall()
    return {"passages": [{"source": key, "text": passage} for key, passage in rows]}
