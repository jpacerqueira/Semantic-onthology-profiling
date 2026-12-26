"""Build the business ontology: typed nodes, typed relations, a confidence and the evidence for each."""

from __future__ import annotations

import re

from . import lexicon as lx
from .analysis import Analysis, plural
from .documents import where

NODE_TYPES = {
    "business": "The company being profiled",
    "concept": "A kind of thing the business deals with",
    "process": "Work with a start, steps and an end",
    "activity": "One step of a process",
    "role": "A job that performs steps. Never a named person",
    "party": "An organisation named in the documents",
    "document": "A PDF or Word file",
    "clause": "A term that matters in an acquisition",
    "dataset": "A table from Excel, CSV or PDF",
}


# How each relation reads from the other end
INVERSE = {
    "leads to": "Comes after", "includes": "Step of", "runs": "Run by", "contains": "Found in", "refers to": "Referred to by", "is a": "Includes", "handles": "Handled by",
    "acts on": "Acted on by", "describes": "Described by", "records": "Recorded in", "performs": "Performed by", "keeps records of": "Recorded by", "names": "Named in",
    "sets the steps of": "Procedure", "involves": "Bound by",
}


class Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self.edges: dict[tuple[str, str, str], dict] = {}

    def node(self, id: str, type: str, label: str, symbol: str, summary: str, evidence: list[dict] | None = None, **props) -> str:
        self.nodes.setdefault(id, {"id": id, "type": type, "label": label, "symbol": symbol, "summary": summary, "evidence": evidence or [], "props": props})
        return id

    def edge(self, a: str, relation: str, b: str, confidence: str = "extracted", score: float = 1.0, note: str = "", **props) -> None:
        if a in self.nodes and b in self.nodes and a != b:
            self.edges.setdefault((a, relation, b), {"source": a, "target": b, "relation": relation, "confidence": confidence,
                                                     "score": round(score, 3), "note": note, "props": props})


def spaced(concept: str) -> str:
    return re.sub(r"(?<!^)([A-Z])", r" \1", concept).capitalize()


def build(a: Analysis) -> dict:
    g = Graph()
    who = a.identity["name"] or "Unidentified business"
    biz = g.node("business", "business", who, lx.camel(who), f"{a.identity['sector']} business, profiled from {plural(len(a.files), 'file')}.",
                 [{"file": f["source"], "where": f["label"], "text": f["value"]} for f in a.identity["facts"]])

    # Concepts and the tables that describe them
    for d in a.sets:
        rows = len(d.frame)
        ds = g.node(f"dataset:{d.id}", "dataset", d.name.replace("_", " "), f"{lx.snake(d.id)}_table", f"{plural(rows, 'row')} and {plural(len(d.columns), 'column')} from {d.file}.",
                    [{"file": d.file, "where": d.name, "text": ", ".join(c.name for c in d.columns)}], rows=rows)
        if d.concept and d.key:
            meaning = lx.CONCEPTS.get(d.concept, ((), "Something this business keeps records of"))[1]
            c = g.node(f"concept:{d.concept}", "concept", spaced(d.concept), d.concept, f"{meaning}. {plural(rows, 'record')} in {d.name.replace('_', ' ')}.",
                       [{"file": d.file, "where": d.name, "text": f"Identified by {d.key}"}], key=d.key, records=rows,
                       attributes=[{"name": x.name, "type": x.type, "meaning": x.meaning} for x in d.columns])
            g.edge(ds, "describes", c, "extracted" if d.concept in lx.CONCEPTS else "inferred", 1.0 if d.concept in lx.CONCEPTS else .7)
            g.edge(biz, "keeps records of", c)
    for d in a.sets:
        for k in d.links:
            to = a.by_id[k.to_dataset]
            if d.concept and to.concept and not d.is_log and f"concept:{d.concept}" in g.nodes:
                g.edge(f"concept:{d.concept}", "refers to", f"concept:{to.concept}", k.confidence, k.coverage, f"{d.name}.{k.column} matches {to.name}.{k.to_column} for {k.coverage:.0%} of values")

    # Processes
    concept_words = {f"concept:{c}": [set(lx.stems(w)) for w in lx.CONCEPTS.get(c, ((c,), ""))[0]] + [lx.stems(spaced(c))]
                     for c in {d.concept for d in a.sets if d.concept and d.key}}
    for p in a.processes:
        file = a.by_id[p.dataset].file
        pid = g.node(f"process:{p.id}", "process", p.name, lx.camel(p.name), f"{p.purpose}. {plural(p.cases, 'case')}, typically {p.median_days:.0f} days.",
                     [{"file": file, "where": p.source, "text": f"{p.events:,} events from {p.first} to {p.last}"}], cases=p.cases, median_days=p.median_days)
        g.edge(biz, "runs", pid)
        g.edge(f"dataset:{p.dataset}", "records", pid)
        if p.case_link and a.by_id[p.case_link[0]].concept:
            g.edge(pid, "handles", f"concept:{a.by_id[p.case_link[0]].concept}", note=f"Each case is one {p.case_link[1]}")
        if p.document:
            step = {act: k.step for k in p.checks for act in k.activities}
        for x in p.activities:
            aid = g.node(f"activity:{p.id}.{lx.snake(x.name)}", "activity", x.name, lx.snake(x.name),
                         f"Step of {p.name}, seen in {plural(x.cases, 'case')}. Typical wait {x.wait_days:.1f} days, {x.time_share:.0%} of all elapsed time.",
                         [{"file": file, "where": p.name, "text": f"{x.events:,} events"}] + ([{"file": p.document, "where": "Procedure", "text": step[x.name]}] if p.document and x.name in step else []),
                         cases=x.cases, wait_days=round(x.wait_days, 2), time_share=round(x.time_share, 4), documented=x.documented)
            g.edge(pid, "includes", aid)
            for r in x.roles:
                g.edge(g.node(f"role:{lx.snake(r)}", "role", r, lx.camel(r), "A role that performs steps in the event logs."), "performs", aid)
            acts = lx.stems(x.name)
            hits = [(max(len(w) for w in ws if w <= acts), c) for c, ws in concept_words.items() if any(w and w <= acts for w in ws)]
            if hits:
                top = max(h[0] for h in hits)
                for n, c in hits:
                    if n == top:
                        g.edge(aid, "acts on", c, "inferred" if top > 1 or len(hits) == 1 else "ambiguous", .8 if len(hits) == 1 else .6, "Matched by the words in the step name")
        for f in p.flows:
            g.edge(f"activity:{p.id}.{lx.snake(f.source)}", "leads to", f"activity:{p.id}.{lx.snake(f.target)}", "extracted", f.count / p.cases if f.count < p.cases else 1.0,
                   f"{plural(f.count, 'time')}, typically after {f.wait_days:.1f} days", count=f.count, wait_days=round(f.wait_days, 2))

    # Documents, parties and clauses
    for d in a.docs:
        kind = a.types[d.file]
        did = g.node(f"document:{lx.snake(d.file)}", "document", d.title, f"{lx.snake(d.file.rsplit('.', 1)[0])}_doc", f"{kind}, {plural(len(d.sections), 'section')}." if d.sections else f"{kind}. A scan with no readable text.",
                     [{"file": d.file, "where": where(s), "text": s.text[:160]} for s in d.sections[:1]], kind=kind)
        for p in a.processes:
            if p.document == d.file:
                g.edge(did, "sets the steps of", f"process:{p.id}", "inferred", sum(bool(k.activities) for k in p.checks) / len(p.checks), "Steps matched to logged activities")
    for p in a.parties:
        if p.is_target:
            pid = biz
        else:
            role = ", ".join(sorted(set(p.roles.values())))
            pid = g.node(f"party:{lx.snake(p.key)}", "party", p.name, lx.camel(p.name), (f"{role}. " if role else "") + f"Named in {plural(len(p.files), 'document')}.",
                         [{"file": f, "where": p.roles.get(f, "Mentioned"), "text": p.name} for f in p.files], roles=role)
            if p.match:
                same = p.match["name"].lower() == p.name.lower()
                g.edge(pid, "is a", f"concept:{p.match['concept']}", "extracted" if same else "inferred", 1.0 if same else .85, f"Same name as {p.match['key']} in the data")
        for f in p.files:
            role = p.roles.get(f)
            g.edge(f"document:{lx.snake(f)}", "names", pid, note=f"as {role}" if role else "")
    for c in a.clauses:
        cid = g.node(f"clause:{c.id}", "clause", c.name, f"{c.id.replace('.', '_')}_clause", c.why, [{"file": q.file, "where": q.where, "text": q.text} for q in c.quotes], severity=c.severity)
        g.edge(f"document:{lx.snake(c.file)}", "contains", cid)
        other = a.other_party(c)
        if other and c.severity in ("high", "medium"):
            g.edge(cid, "involves", f"party:{lx.snake(other.key)}", "inferred", .8, "The other side of the contract, or named in the clause")
    for f in a.findings:
        for n in f["nodes"]:
            if n in g.nodes:
                g.nodes[n]["props"].setdefault("findings", []).append(f["id"])

    # Two nodes of different kinds may share a symbol. KiroGraph looks symbols up by name, so keep them unique.
    seen: dict[str, int] = {}
    for n in g.nodes.values():
        k = n["symbol"].lower()
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1:
            n["symbol"] += {"party": "Party", "role": "Role", "process": "Process"}.get(n["type"], f"_{seen[k]}")
    nodes = list(g.nodes.values())
    _layout(nodes, list(g.edges.values()))
    return {"nodes": nodes, "edges": list(g.edges.values())}


def _layout(nodes: list[dict], edges: list[dict]) -> None:
    """Fixed positions, so the same matter always draws the same picture."""
    import networkx as nx

    strength = {"includes": 3.0, "describes": 3.0, "contains": 2.5, "involves": 2.0, "records": 1.5, "handles": 2.0, "leads to": 1.2, "runs": .8, "keeps records of": .5}
    G = nx.Graph()
    for e in edges:
        G.add_edge(e["source"], e["target"], weight=strength.get(e["relation"], 1.0))
    main = max(nx.connected_components(G), key=len) if G else set()
    pos = nx.spring_layout(G.subgraph(main), seed=7, k=3.2 / len(main) ** .5, iterations=600) if main else {}
    xy = {n: [float(x) * WIDE / 2, float(y) * TALL / 2] for n, (x, y) in pos.items()}
    # Things nothing connects to wait in a row along the bottom.
    for i, n in enumerate(n for n in (x["id"] for x in nodes) if n not in xy):
        xy[n] = [-WIDE / 2 + 90 + i * 190, TALL / 2 + 60]
    _spread(list(xy.values()))
    for n in nodes:
        n["x"], n["y"] = round(xy[n["id"]][0], 1), round(xy[n["id"]][1], 1)


WIDE, TALL = 1500, 1050
BOX = 122, 50           # room for a symbol and the label under it


def _spread(points: list[list[float]]) -> None:
    """Push overlapping boxes apart, a little at a time, until every label has room."""
    for _ in range(400):
        moved = False
        for i, a in enumerate(points):
            for b in points[i + 1:]:
                dx, dy = b[0] - a[0], b[1] - a[1]
                ox, oy = BOX[0] - abs(dx), BOX[1] - abs(dy)
                if ox > 0 and oy > 0:
                    moved = True
                    if ox / BOX[0] < oy / BOX[1]:
                        step = ox / 4 * (1 if dx >= 0 else -1)
                        a[0], b[0] = a[0] - step, b[0] + step
                    else:
                        step = oy / 4 * (1 if dy >= 0 else -1)
                        a[1], b[1] = a[1] - step, b[1] + step
        if not moved:
            break
