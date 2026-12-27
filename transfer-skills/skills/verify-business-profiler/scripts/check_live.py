"""Check a profiled matter against the real KiroGraph. Runs inside the app container:

docker compose exec -T app python - < transfer-skills/skills/verify-business-profiler/scripts/check_live.py
"""

import asyncio
import os
import sqlite3
import sys

from profiler import store
from profiler.ui import kiro

failed = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global failed
    failed += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail and not ok else ""))


async def main() -> None:
    slug = os.environ.get("MATTER")
    m = store.get(slug) if slug else next(iter(store.all_matters()), None)
    model = m.model() if m else None
    if not model:
        sys.exit("No profiled matter found. Load the sample deal and profile it first.")
    print(f"Matter: {m.name} ({m.slug})")
    check("profile is up to date with the files", not m.stale(), "choose Profile again")
    nodes = model["graph"]["nodes"]
    by = {n["id"]: n for n in nodes}

    async def ask(tool: str, args: dict, expect: str) -> None:
        ok, text = await kiro.call(m.slug, tool, args)
        check(f"{tool} {args}", ok and expect.lower() in text.lower(), text[:200])

    await ask("kirograph_status", {}, f"Symbols: {len(nodes)}")
    flow = next((e for e in model["graph"]["edges"] if e["relation"] == "leads to"), None)
    if flow:
        a, b = by[flow["source"]], by[flow["target"]]
        await ask("kirograph_callers", {"symbol": b["symbol"]}, a["symbol"])
        await ask("kirograph_context", {"task": kiro.vocabulary(model, b["label"])}, b["symbol"])
        await ask("kirograph_node", {"symbol": b["symbol"], "detail": "full"}, f"## {b['label']}")
    concept = next((n for n in nodes if n["type"] == "concept"), None)
    if concept:
        await ask("kirograph_impact", {"symbol": concept["symbol"], "depth": 1}, "may affect")
    clause = next((f for f in model["findings"] if f["lens"] == "Contracts"), None)
    if clause:
        await ask("kirograph_mem_search", {"query": clause["title"].split(":")[0]}, clause["title"].split(":")[0])
    if model["datasets"]:
        await ask("kirograph_data_list", {}, "data-" + model["datasets"][0]["id"])

    db = sqlite3.connect(m.path / "pack" / ".kirograph" / "kirograph.db")
    for x in model["metrics"]:
        if x["sql"]:
            got = db.execute(x["sql"]).fetchone()[0]
            check(f"metric {x['id']}", got is not None and abs(got - x["value"]) <= abs(x["value"]) * 1e-3 + 1e-9, f"{got} is not {x['value']}")


asyncio.run(main())
print("All checks passed" if not failed else f"{failed} checks failed")
sys.exit(bool(failed))
