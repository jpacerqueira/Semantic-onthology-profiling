"""ECharts options for the ontology graph and the process maps."""

from __future__ import annotations

import math
import textwrap

from .theme import esc

FONT = '"Atkinson Next", system-ui, sans-serif'
# Orange is work, blue is records, pink is organisations, grey and red are paper.
LOOK = {  # type: (colour, shape, size, plural)
    "business": ("#14573f", "roundRect", 40, "Business"), "process": ("#b8560f", "roundRect", 30, "Processes"), "activity": ("#e39a55", "circle", 15, "Steps"),
    "role": ("#7a5a12", "triangle", 17, "Roles"), "concept": ("#2461a6", "circle", 28, "Concepts"), "dataset": ("#86b2df", "rect", 14, "Tables"),
    "party": ("#a83a78", "diamond", 23, "Organisations"), "document": ("#5b6a72", "rect", 17, "Documents"), "clause": ("#c0392b", "circle", 11, "Clauses"),
}
LINE = {"extracted": "solid", "inferred": "dashed", "ambiguous": "dotted"}


def _wrap(text: str, width: int = 19) -> str:
    """Two short lines at most, so labels keep to their own space."""
    lines = textwrap.wrap(text, width)
    return "\n".join(lines[:2]) + ("…" if len(lines) > 2 else "")


def _around(focus: str, nodes: list[dict], edges: list[dict]) -> dict[str, tuple[float, float]]:
    """One thing in the middle, what it touches in a ring, same relations side by side."""
    how = {e["target"] if e["source"] == focus else e["source"]: e["relation"] for e in edges if focus in (e["source"], e["target"])}
    ring = sorted((n for n in nodes if n["id"] != focus), key=lambda n: (how.get(n["id"], ""), n["type"], n["label"]))
    out = {focus: (0.0, 0.0)}
    for i, n in enumerate(ring):
        turn = 2 * math.pi * (i + .5) / len(ring)
        far = 1.0 if len(ring) <= 14 or i % 2 else .68
        out[n["id"]] = (430 * far * math.cos(turn), 290 * far * math.sin(turn))
    return out


def ontology(graph: dict, types: set[str], focus: str | None, only_near: bool) -> dict:
    edges = graph["edges"]
    near = {focus} | {e["target"] for e in edges if e["source"] == focus} | {e["source"] for e in edges if e["target"] == focus} if focus else set()
    nodes = [n for n in graph["nodes"] if (n["id"] in near if only_near and focus else n["type"] in types or n["id"] == focus)]
    ids = {n["id"] for n in nodes}
    close = bool(only_near and focus)
    place = _around(focus, nodes, edges) if close else {n["id"]: (n["x"], n["y"]) for n in nodes}
    data = []
    for n in nodes:
        colour, shape, size, _ = LOOK[n["type"]]
        lit = not focus or n["id"] in near
        data.append({
            "name": n["id"], "x": place[n["id"]][0], "y": place[n["id"]][1], "symbol": shape, "symbolSize": size * (1.25 if n["id"] == focus else 1),
            "itemStyle": {"color": colour, "opacity": 1 if lit else .22, "borderColor": "#16211d" if n["id"] == focus else "#fff", "borderWidth": 3 if n["id"] == focus else 1},
            "label": {"show": lit, "formatter": _wrap(n["label"].replace("{", "(")), "position": "bottom", "distance": 4, "color": "#16211d", "fontFamily": FONT,
                      "lineHeight": 14, "fontSize": 13.5 if n["type"] in ("business", "process", "concept") else 12, "fontWeight": 600 if n["type"] in ("business", "process", "concept") else 400,
                      "textBorderColor": "#fff", "textBorderWidth": 3},
            "tooltip": {"formatter": f"<b>{esc(n['label'])}</b><br>{esc(n['summary'])}"},
        })
    links = []
    for e in edges:
        if e["source"] in ids and e["target"] in ids and (not close or focus in (e["source"], e["target"])):
            lit = not focus or focus in (e["source"], e["target"])
            links.append({"source": e["source"], "target": e["target"],
                          "lineStyle": {"type": LINE[e["confidence"]], "width": 2 if lit and focus else 1.2, "opacity": .75 if lit else .12, "color": "#6d7d76", "curveness": .06},
                          "label": {"show": close and lit and len(nodes) <= 24, "formatter": e["relation"], "fontSize": 12, "color": "#52615b", "fontFamily": FONT, "textBorderColor": "#fff", "textBorderWidth": 3},
                          "tooltip": {"formatter": esc(e["relation"]) + (f"<br>{esc(e['note'])}" if e["note"] else "")}})
    return {
        "animation": False,
        "tooltip": {"confine": True, "extraCssText": "max-width:340px;white-space:normal", "textStyle": {"fontFamily": FONT, "color": "#16211d"}},
        "series": [{"type": "graph", "layout": "none", "roam": True, "scaleLimit": {"min": .5, "max": 6}, "left": 90 if close else 50, "right": 90 if close else 50, "top": 40 if close else 20, "bottom": 60 if close else 36, "preserveAspect": True, "data": data, "links": links,
                    "edgeSymbol": ["none", "arrow"], "edgeSymbolSize": 6, **({} if close else {"labelLayout": {"hideOverlap": True}}), "emphasis": {"scale": 1.15}, "cursor": "pointer"}],
    }


def process_map(p: dict) -> dict:
    """Left to right. The usual path is a straight line, other steps sit above and below it."""
    main = list(dict.fromkeys(p["variants"][0]["path"])) if p["variants"] else [a["name"] for a in p["activities"]]
    rank = {name: float(i) for i, name in enumerate(main)}
    pos = {a["name"]: a["position"] for a in p["activities"]}
    y = {name: 0.0 for name in main}
    side = 1
    for a in sorted((a for a in p["activities"] if a["name"] not in rank), key=lambda a: a["position"]):
        before = [rank[n] for n in main if pos[n] <= a["position"]]
        rank[a["name"]], y[a["name"]] = (max(before) if before else 0) + .5, side * 1.0
        side = -side
    slow = max(p["activities"], key=lambda a: a["time_share"])["name"]
    data = [{
        "name": a["name"], "x": rank[a["name"]] * 170, "y": y[a["name"]] * 100, "symbol": "roundRect", "symbolSize": [112, 46],
        "itemStyle": {"color": "#b8560f" if a["name"] == slow and a["time_share"] >= .4 else "#fff" if a["documented"] is not False or not p["document"] else "#fff6e3",
                      "borderColor": "#b8560f" if a["documented"] is not False or not p["document"] else "#c9a14e", "borderWidth": 1.5, "borderType": "solid" if a["documented"] is not False or not p["document"] else "dashed"},
        "label": {"show": True, "position": "inside", "formatter": a["name"], "width": 102, "overflow": "break", "lineHeight": 15, "fontSize": 13, "fontFamily": FONT, "fontWeight": 600,
                  "color": "#fff" if a["name"] == slow and a["time_share"] >= .4 else "#16211d"},
        "tooltip": {"formatter": f"<b>{esc(a['name'])}</b><br>{a['cases']:,} cases<br>Typical wait {a['wait_days']:.1f} days"},
    } for a in p["activities"]]
    links = []
    for f in p["flows"]:
        if f["source"] == f["target"] or f["count"] / p["cases"] < .02:
            continue
        hop = rank[f["target"]] - rank[f["source"]]
        flat = y[f["source"]] == y[f["target"]] == 0
        links.append({"source": f["source"], "target": f["target"],
                      "lineStyle": {"width": 1 + 6 * f["count"] / p["cases"], "color": "#8b9a93", "opacity": .8, "curveness": 0 if flat and hop == 1 else .38 if flat else .12},
                      "label": {"show": True, "formatter": f"{f['count']:,}", "fontSize": 12, "fontFamily": FONT, "color": "#16211d", "textBorderColor": "#fff", "textBorderWidth": 3},
                      "tooltip": {"formatter": f"{esc(f['source'])} to {esc(f['target'])}<br>{f['count']:,} times, typically after {f['wait_days']:.1f} days"}})
    return {
        "animation": False, "tooltip": {"confine": True, "textStyle": {"fontFamily": FONT, "color": "#16211d"}},
        "series": [{"type": "graph", "layout": "none", "roam": "move", "left": 74, "right": 74, "top": 40, "bottom": 40, "preserveAspect": True, "data": data, "links": links, "edgeSymbol": ["none", "arrow"], "edgeSymbolSize": 9}],
    }
