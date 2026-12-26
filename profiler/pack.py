"""Write the business ontology as a KiroGraph project.

KiroGraph is a graph of source code. It answers "who calls this function?" by following `calls`
edges, and shows a symbol by reading lines of a file. A process has the same shape: one step
leads to the next. So each business node becomes a section of a Markdown file plus a row in
KiroGraph's own `nodes` table, and KiroGraph's tools work on a business without any change:

    kirograph_callers  Approve Order   -> the steps that lead to it
    kirograph_impact   Customer        -> what depends on the customer record
    kirograph_node     ...             -> the definition, with evidence

Documents and tables are written as Markdown and CSV for KiroGraph to index itself.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sqlite3
import tempfile
import time
import zipfile
from collections import defaultdict
from pathlib import Path

from . import lexicon as lx
from . import tabular
from .analysis import Analysis
from .documents import redact

SCHEMA = Path(__file__).parent / "kirograph_schema"

# Business type -> (KiroGraph node kind, file that holds the definitions)
KIND = {
    "business": ("namespace", "business"), "concept": ("class", "concepts"), "process": ("module", "processes"), "activity": ("function", "processes"),
    "role": ("interface", "roles"), "party": ("component", "parties"), "document": ("file", "documents"), "clause": ("type_alias", "clauses"), "dataset": ("struct", "datasets"),
}
# Business relation -> KiroGraph edge kind
EDGE = {
    "leads to": "calls", "includes": "contains", "runs": "contains", "contains": "contains", "refers to": "references", "is a": "implements",
    "handles": "references", "acts on": "references", "describes": "type_of", "records": "references", "performs": "references",
    "keeps records of": "references", "names": "references", "sets the steps of": "references", "involves": "references",
}
TITLES = {"business": "Business", "concepts": "Concepts", "processes": "Processes", "roles": "Roles", "parties": "Parties", "documents": "Documents", "clauses": "Clauses", "datasets": "Datasets"}
CONFIG = {
    "version": 1, "exclude": ["contracts/**", "**/*.json", "**/*.yaml", "**/*.yml", "**/.kirograph/**"],
    "enableDocs": True, "docsInclude": ["documents/**/*.md"], "docsContextLimit": 3, "enableData": True, "dataInclude": ["data/**/*.csv"], "dataContextLimit": 2,
    "enableMemory": True, "enableNavigation": True, "trackCallSites": True, "enableCodeHealth": True, "enableAgentUtils": False,
}


def write_pack(final: Path, model: dict, a: Analysis, salt: str) -> None:
    """Build beside the old pack, then swap, so a running KiroGraph never sees half a pack."""
    pack = final.with_name(final.name + ".new")
    shutil.rmtree(pack, ignore_errors=True)
    for d in ("ontology", "documents", "data", "contracts", ".kirograph"):
        (pack / d).mkdir(parents=True)
    places = _ontology(pack, model)
    _documents(pack, model)
    _data(pack, a, salt)
    for d in model["datasets"]:
        (pack / "contracts" / f"{d['id']}.yaml").write_text(_yaml(d["contract"]))
    (pack / "graph.json").write_text(json.dumps({"business": model["identity"]["name"], **model["graph"]}, indent=1))
    (pack / "semantic_layer.json").write_text(json.dumps({"metrics": model["metrics"]}, indent=1))
    (pack / "ontology.ttl").write_text(_turtle(model))
    (pack / "AGENTS.md").write_text(_agents(model))
    (pack / ".kirograph" / "config.json").write_text(json.dumps(CONFIG, indent=2))
    _database(pack, model, places)
    old = final.with_name(final.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if final.exists():
        final.rename(old)
    pack.rename(final)
    shutil.rmtree(old, ignore_errors=True)


def zip_pack(pack: Path) -> bytes:
    """The pack as one download. The database is copied through SQLite because KiroGraph may have it open."""
    with tempfile.TemporaryDirectory() as tmp:
        copy, out = Path(tmp) / "kirograph.db", Path(tmp) / "pack.zip"
        src, dst = sqlite3.connect(pack / ".kirograph" / "kirograph.db"), sqlite3.connect(copy)
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
        src.close(), dst.close()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(pack.rglob("*")):
                if p.is_file() and not p.name.startswith("kirograph.db"):
                    z.write(p, p.relative_to(pack))
            z.write(copy, ".kirograph/kirograph.db")
        return out.read_bytes()


def symbol_path(model: dict, n: dict) -> str:
    """business::process::step, KiroGraph's qualified name."""
    root = model["graph"]["nodes"][0]["symbol"]
    if n["type"] == "business":
        return root
    if n["type"] == "activity":
        proc = "process:" + n["id"].split(":", 1)[1].split(".")[0]
        owner = next(x for x in model["graph"]["nodes"] if x["id"] == proc)
        return f"{root}::{owner['symbol']}::{n['symbol']}"
    return f"{root}::{n['symbol']}"


def signature(n: dict) -> str:
    p = n["props"]
    if n["type"] == "activity":
        return f"step {n['label']}: {p['cases']} cases, wait {p['wait_days']} days, {p['time_share']:.0%} of elapsed time"
    if n["type"] == "process":
        return f"process {n['label']}: {p['cases']} cases, median {p['median_days']:.1f} days"
    if n["type"] == "concept":
        return f"concept {n['label']}({', '.join(x['name'] for x in p['attributes'])})"
    return f"{n['type']} {n['label']}"


def _ontology(pack: Path, model: dict) -> dict[str, tuple[str, int, int]]:
    """Each node as a Markdown section. Returns where each one sits: file, first line, last line."""
    nodes, edges = model["graph"]["nodes"], model["graph"]["edges"]
    label = {n["id"]: n["label"] for n in nodes}
    out_, in_ = defaultdict(list), defaultdict(list)
    for e in edges:
        out_[e["source"]].append(e)
        in_[e["target"]].append(e)
    findings = {f["id"]: f for f in model["findings"]}
    places: dict[str, tuple[str, int, int]] = {}
    for stem, title in TITLES.items():
        mine = [n for n in nodes if KIND[n["type"]][1] == stem]
        if not mine:
            continue
        lines = [f"# {title} of {nodes[0]['label']}", ""]
        for n in mine:
            start = len(lines) + 1
            lines += [f"## {n['label']}", "", f"`{n['symbol']}` ({n['type']}). {n['summary']}", ""]
            for x in n["props"].get("attributes", []):
                lines.append(f"- {x['name']}: {x['type']}, {x['meaning']}")
            for e in out_[n["id"]]:
                lines.append(f"- {e['relation']} **{label[e['target']]}** ({e['confidence']}{', ' + e['note'] if e['note'] else ''})")
            for e in in_[n["id"]]:
                lines.append(f"- **{label[e['source']]}** {e['relation']} this ({e['confidence']}{', ' + e['note'] if e['note'] else ''})")
            for f in n["props"].get("findings", []):
                lines.append(f"- Finding {f} ({findings[f]['severity']}): {findings[f]['title']}")
            for ev in n["evidence"]:
                lines.append(f"- Evidence: {ev['file']}, {ev['where']}: \"{redact(ev['text'])}\"")
            places[n["id"]] = (f"ontology/{stem}.md", start, len(lines))
            lines.append("")
        (pack / "ontology" / f"{stem}.md").write_text("\n".join(lines))
    return places


def _documents(pack: Path, model: dict) -> None:
    for d in model["documents"]:
        lines = [f"# {d['title']}", "", f"Source file: {d['file']}. Type: {d['type']}.", ""]
        for s in d["sections"]:
            lines += [f"## {s['heading']}" + (f" (page {s['page']})" if s["page"] else ""), "", s["text"], ""]
        if not d["sections"]:
            lines.append("This file is a scan with no readable text.")
        (pack / "documents" / f"{d['id']}.md").write_text("\n".join(lines))


def _data(pack: Path, a: Analysis, salt: str) -> None:
    staff = tabular.people_keys(a.sets)
    for d in a.sets:
        df = tabular.masked_frame(d, salt, staff)
        for c in d.columns:
            if c.type == "date" and c.name in df:
                s = df[c.name]
                if s.notna().any():
                    whole_days = (s.dropna() == s.dropna().dt.normalize()).all()
                    df[c.name] = s.dt.strftime("%Y-%m-%d" if whole_days else "%Y-%m-%d %H:%M")
        df.to_csv(pack / "data" / f"{d.id}.csv", index=False, quoting=csv.QUOTE_MINIMAL)


def _database(pack: Path, model: dict, places: dict[str, tuple[str, int, int]]) -> None:
    """Fill KiroGraph's own schema (vendored, MIT). Its schema version rows are left for KiroGraph to add."""
    db = sqlite3.connect(pack / ".kirograph" / "kirograph.db")
    now = int(time.time() * 1000)
    db.executescript((SCHEMA / "schema.sql").read_text())
    db.executescript((SCHEMA / "memory-schema.sql").read_text())
    path = {n["id"]: symbol_path(model, n) for n in model["graph"]["nodes"]}
    # KiroGraph 1.6.4 looks up full-text hits with `id IN (SELECT rowid ...)`. That only finds a node
    # whose id is its row number, so these are. The business id is kept in `decorators`.
    row = {n["id"]: i for i, n in enumerate(model["graph"]["nodes"], 1)}
    for n in model["graph"]["nodes"]:
        file, first, last = places[n["id"]]
        # `files` stays empty on purpose: a KiroGraph sync removes the nodes of files it cannot parse
        # as code, but only for paths listed there.
        db.execute("INSERT INTO nodes (rowid, id, kind, name, qualified_name, file_path, language, start_line, end_line, docstring, signature, is_exported, decorators, updated_at)"
                   " VALUES (?,?,?,?,?,?,'unknown',?,?,?,?,1,?,?)",
                   (row[n["id"]], str(row[n["id"]]), KIND[n["type"]][0], n["symbol"], path[n["id"]], file, first, last, f"{n['label']}. {n['summary']}", signature(n), json.dumps([f"business:{n['type']}", f"id:{n['id']}"]), now))
    db.execute("INSERT INTO nodes_fts (rowid, id, name, qualified_name, docstring, signature) SELECT rowid, id, name, qualified_name, docstring, signature FROM nodes")
    for e in model["graph"]["edges"]:
        meta = {"relation": e["relation"], "note": e["note"], **e["props"]}
        db.execute("INSERT INTO edges (source, target, kind, metadata, confidence, confidence_score) VALUES (?,?,?,?,?,?)",
                   (str(row[e["source"]]), str(row[e["target"]]), EDGE[e["relation"]], json.dumps(meta), e["confidence"], e["score"]))
    session = "profile-" + hashlib.sha256(str(now).encode()).hexdigest()[:12]
    db.execute("INSERT INTO mem_sessions (id, ide, cwd, started_at, ended_at) VALUES (?, 'business-profiler', ?, ?, ?)", (session, model["matter"], now, now))
    for f in model["findings"]:
        text = f"{f['title']}. {f['detail']} {f['why']}" + (f" Ask: {f['ask']}" if f["ask"] else "")
        oid = f"finding-{f['id'].lower()}"
        db.execute("INSERT OR IGNORE INTO mem_observations (id, session_id, content, content_hash, kind, source, tags, created_at, topic_key) VALUES (?,?,?,?,?,'agent',?,?,?)",
                   (oid, session, text, hashlib.sha256(text.encode()).hexdigest(), "error" if f["severity"] == "high" else "pattern", json.dumps(["due-diligence", f["severity"], f["lens"].lower()]), now, f"finding/{lx.snake(f['title'])[:60]}"))
        db.execute("INSERT INTO mem_fts (id, content, kind) VALUES (?,?,?)", (oid, text, "pattern"))
        for n in f["nodes"]:
            if n in path:
                db.execute("INSERT OR IGNORE INTO mem_links (observation_id, qualified_name, relevance) VALUES (?,?,1.0)", (oid, path[n]))
    db.commit()
    db.close()


def _yaml(c: dict) -> str:
    q = lambda v: json.dumps(v, ensure_ascii=False)
    lines = [f"dataset: {c['dataset']}", f"source: {q(c['source'])}", f"concept: {c['concept'] or 'null'}", f"key: {q(c['key']) if c['key'] else 'null'}", f"rows: {c['rows']}", "columns:"]
    for col in c["columns"]:
        lines.append(f"  - name: {q(col['name'])}")
        lines += [f"    {k}: {q(v)}" for k, v in col.items() if k != "name"]
    lines.append("broken: " + ("[]" if not c["broken"] else ""))
    lines += [f"  - {q(b)}" for b in c["broken"]]
    return "\n".join(lines) + "\n"


def _turtle(model: dict) -> str:
    """The same graph as RDF, for tools that speak OWL."""
    q = lambda s: json.dumps(str(s), ensure_ascii=False)
    iri = {n["id"]: f"b:{n['type']}_{n['symbol'].replace('&', '')}" for n in model["graph"]["nodes"]}
    out = ["@prefix b: <urn:business-profile:> .", "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .", "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
           "@prefix owl: <http://www.w3.org/2002/07/owl#> .", "", "<urn:business-profile> a owl:Ontology .", ""]
    out += [f"b:{t.capitalize()} a owl:Class ." for t in KIND]
    out += [f"b:{lx.snake(r)} a owl:ObjectProperty ; rdfs:label {q(r)} ." for r in EDGE] + [""]
    out += [f"{iri[n['id']]} a b:{n['type'].capitalize()} ; rdfs:label {q(n['label'])} ; rdfs:comment {q(n['summary'])} ." for n in model["graph"]["nodes"]] + [""]
    out += [f"{iri[e['source']]} b:{lx.snake(e['relation'])} {iri[e['target']]} ." for e in model["graph"]["edges"]]
    return "\n".join(out) + "\n"


def _agents(model: dict) -> str:
    names = [p["name"] for p in model["processes"]]
    first = model["processes"][0]["activities"][-1]["name"] if model["processes"] else "Customer"
    return f"""# How to query this business

This folder is a KiroGraph project that describes **{model['identity']['name']}**, not source code.
It was profiled from {len(model['files'])} files. Processes: {', '.join(names) or 'none found'}.

| Business | KiroGraph |
|---|---|
| Concept | class |
| Process | module |
| Step | function |
| "leads to" between steps | calls |
| Role | interface |
| Organisation | component |
| Contract clause | type_alias |
| Finding | memory observation linked to its nodes |

- Start with `kirograph_context`. Give it the words that matter, in the singular (`approve purchase order`), not a sentence: every word must match.
- `kirograph_callers` on a step gives the steps before it. `kirograph_callees` gives the steps after it. Try `{lx.snake(first)}`.
- `kirograph_impact` on a concept gives what depends on it.
- `kirograph_node` with `detail: "full"` gives the definition and its evidence.
- `kirograph_mem_search` finds the due diligence findings.
- `kirograph_docs_search` and `kirograph_data_query` reach the source text and rows.
- `semantic_layer.json` holds each metric with the SQL that produces it from `.kirograph/kirograph.db`.

To serve this folder from any machine with Node 22.16 or later, run these in it:

    npx kirograph@1.6.4 docs reindex
    npx kirograph@1.6.4 data reindex
    npx kirograph@1.6.4 serve --mcp --path .

Rules: quote the evidence line when you state a fact. Relations marked `inferred` or `ambiguous` are the
profiler's reading, not a record. Personal data is masked: do not try to identify people.
"""
