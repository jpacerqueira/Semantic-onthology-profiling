"""Client of the KiroGraph bridge."""

from __future__ import annotations

import os
import re

import httpx

from .. import lexicon as lx

URL = os.environ.get("KIROGRAPH_URL", "http://kirograph:7070")


async def call(matter: str, tool: str, args: dict) -> tuple[bool, str]:
    """(worked, text). The text is what an agent would read, minus KiroGraph's own token accounting."""
    try:
        async with httpx.AsyncClient(timeout=130) as c:
            r = await c.post(f"{URL}/call", json={"matter": matter, "tool": tool, "args": args})
        data = r.json()
    except (httpx.HTTPError, ValueError):
        return False, "KiroGraph is not answering. Check that the kirograph container is running: docker compose ps"
    if r.status_code != 200:
        return False, data.get("error", "KiroGraph returned an error")
    text = re.sub(r"\n*\[kirograph_metrics:.*?\]\s*$", "", data["text"], flags=re.S)
    return not data["failed"], text.strip() or "KiroGraph found nothing."


def vocabulary(model: dict, question: str) -> str:
    """Rewrite a question in the words of the ontology. 'Who approves purchase orders?' -> 'approve purchase order'.

    KiroGraph needs every word to match, so words the ontology does not use are dropped."""
    split = lambda text: re.findall(r"[a-z0-9]+", text.lower())
    nodes = model["graph"]["nodes"]
    # The shortest form wins, so "orders" becomes "order".
    known = {lx.stem(w): w for w in sorted({w for n in nodes for w in split(n["label"])}, key=lambda w: (-len(w), w))}
    words = list(dict.fromkeys(known[lx.stem(w)] for w in split(question) if len(w) > 2 and lx.stem(w) in known))
    if not words:
        return question
    # Keep the words that go together in one label, and prefer a step when labels tie.
    hits = lambda n: [w for w in words if w in split(n["label"])]
    return " ".join(hits(max(nodes, key=lambda n: (len(hits(n)), n["type"] == "activity"))))
