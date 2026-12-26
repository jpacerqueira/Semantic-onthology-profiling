"""One matter in, one business profile out.

    python -m profiler.pipeline <folder of files> <output folder>
"""

from __future__ import annotations

import json
import secrets
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from . import documents as dx
from . import ingest, ontology, process, tabular
from . import lexicon as lx
from .analysis import Analysis
from .pack import write_pack

STAGES = ["Reading files", "Profiling the data", "Reading the documents", "Finding the processes", "Testing statements", "Building the ontology", "Writing the KiroGraph pack"]


def run(sources: Path, out: Path, matter: str = "", progress: Callable[[int, str], None] = lambda i, note: None) -> dict:
    started = time.time()
    paths = sorted(p for p in sources.iterdir() if p.is_file() and not p.name.startswith((".", "~$")))
    if not paths:
        raise ValueError("There are no files to profile.")
    files = []
    for p in paths:
        progress(0, p.name)
        files.append(ingest.read_file(p))
    tables, docs = [t for f in files for t in f.tables], [d for f in files for d in f.docs]

    progress(1, f"{len(tables)} tables")
    sets = tabular.profile(tables)
    progress(2, f"{len(docs)} documents")
    types = {d.file: dx.classify(d) for d in docs}
    parties = dx.parties(docs, sets)
    clauses = [c for d in docs for c in dx.clauses(d, types[d.file])]
    said = dx.statements(docs, types)
    progress(3, "Event logs, milestone dates and written procedures")
    processes = process.discover(sets, docs, types)
    progress(4, f"{len(said)} statements")
    a = Analysis(sets, docs, types, parties, clauses, processes, said, files)
    progress(5, "")
    graph = ontology.build(a)

    out.mkdir(parents=True, exist_ok=True)
    salt_file = out / ".salt"
    if not salt_file.exists():
        salt_file.write_text(secrets.token_hex(16))
    model = _model(matter, a, graph)
    progress(6, "")
    write_pack(out / "pack", model, a, salt_file.read_text())
    model["seconds"] = round(time.time() - started, 1)
    (out / "model.json").write_text(json.dumps(model, indent=1, default=str))
    return model


def _model(matter: str, a: Analysis, graph: dict) -> dict:
    """Everything the UI and agents need, without raw rows or personal values."""
    staff = tabular.people_keys(a.sets)
    datasets = []
    for d in a.sets:
        cols = [asdict(c) for c in d.columns]
        for c in cols:
            if (d.id, c["name"]) in staff:
                c["samples"], c["minimum"], c["maximum"] = [], None, None
        datasets.append({"id": d.id, "name": d.name, "file": d.file, "origin": d.origin, "rows": len(d.frame), "concept": d.concept, "key": d.key, "is_log": d.is_log,
                         "columns": cols, "links": [asdict(k) for k in d.links], "contract": tabular.contract(d, a.by_id)})
    procs = []
    for p in a.processes:
        q = {k: v for k, v in p.__dict__.items() if k != "log"}
        q["activities"] = [asdict(x) for x in p.activities]
        q["flows"] = [asdict(x) for x in p.flows]
        q["checks"] = [asdict(x) for x in p.checks]
        procs.append(q)
    return {
        "matter": matter or a.identity["name"] or "Untitled matter",
        "identity": a.identity,
        "files": [{"file": f.file, "kind": f.kind, "size": f.size, "sha256": f.sha256, "status": f.status, "note": f.note} for f in a.files],
        "datasets": datasets,
        "documents": [{"id": lx.snake(d.file), "file": d.file, "title": d.title, "type": a.types[d.file], "pages": d.pages,
                       "sections": [{"heading": s.heading, "text": dx.redact(s.text), "page": s.page, "steps": s.steps} for s in d.sections],
                       "clauses": [asdict(c) for c in a.clauses if c.file == d.file],
                       "parties": [{"name": p.name, "role": p.roles.get(d.file)} for p in a.parties if d.file in p.files]} for d in a.docs],
        "parties": [asdict(p) for p in a.parties],
        "processes": procs,
        "metrics": a.metrics,
        "statements": a.statements,
        "findings": a.findings,
        "data_value": a.data_value(),
        "graph": graph,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    m = run(Path(sys.argv[1]), Path(sys.argv[2]), progress=lambda i, note: print(f"{STAGES[i]:<28}{note}"))
    print(f"\n{m['identity']['name']} · {m['identity']['sector']} · {len(m['graph']['nodes'])} nodes, {len(m['graph']['edges'])} relations in {m['seconds']}s\n")
    for f in m["findings"]:
        print(f"{f['id']} {f['severity']:<7}{f['title']}\n             {f['detail'][:150]}")
