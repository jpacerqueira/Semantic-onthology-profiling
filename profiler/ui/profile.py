"""Page 2: the business as the profiler sees it. Every view has its own address."""

from __future__ import annotations

import json
import re

from nicegui import ui

from .. import store
from ..analysis import gbp, plural
from ..ontology import INVERSE, NODE_TYPES
from . import charts, kiro
from .theme import button, esc, header, html, link

TABS = {"summary": "Summary", "ontology": "Ontology", "processes": "Processes", "data": "Data", "documents": "Documents", "agents": "Agents"}
SEVERITY = {"high": "Settle before signing", "medium": "Check or negotiate", "low": "Know about"}
LENSES = {"Behaviour": "how people really work", "Contracts": "what the papers bind it to", "Performance": "where time goes", "Matching": "whether sources agree", "Data": "whether records can be trusted"}


def page(m: store.Matter | None, tab: str, **at: str) -> None:
    header("profile", m)
    model = m.model() if m else None
    with ui.element("main").classes("wrap"):
        if not model:
            q = f"?matter={m.slug}" if m else ""
            html(f'<h1>Nothing to show yet</h1><p style="margin:12px 0">Load the files of a business and profile them first.</p><a href="/{q}">Go to Load files</a>').style("padding-top:64px")
            return
        tab = tab if tab in TABS else "summary"
        i = model["identity"]
        date = f"{int(i['as_of'][8:])} {['January','February','March','April','May','June','July','August','September','October','November','December'][int(i['as_of'][5:7]) - 1]} {i['as_of'][:4]}"
        html(f'<h1>{esc(i["name"] or model["matter"])}</h1><p class="soft" style="margin-top:6px">{esc(i["sector"])}. Records up to {date}. Matter: {esc(m.name)}.</p>').style("padding-top:30px")
        if m.stale():
            html(f'<p style="color:var(--medium);margin-top:8px">Files have changed since this profile was made. <a href="/?matter={m.slug}">Profile them again</a></p>')
        html("".join(f'<a href="{link(t, m.slug)}"{" aria-current=page" if t == tab else ""}>{name}</a>' for t, name in TABS.items()), "tabs", "nav")
        with ui.element("div").classes("panel"):
            {"summary": _summary, "ontology": _ontology, "processes": _processes, "data": _data, "documents": _documents, "agents": _agents}[tab](m.slug, model, at)


# ── shared pieces ────────────────────────────────────────────────────────────

def quote(slug: str, model: dict, ev: dict) -> str:
    doc = next((d["id"] for d in model["documents"] if d["file"] == ev["file"]), None)
    file = f'<a href="{link("documents", slug, doc=doc)}">{esc(ev["file"])}</a>' if doc else esc(ev["file"])
    return f'<div class="quote"><q>{esc(ev["text"])}</q><span class="soft">{file}, {esc(ev["where"])}</span></div>'


def finding(slug: str, model: dict, f: dict, open_: bool = False) -> str:
    label = {n["id"]: n["label"] for n in model["graph"]["nodes"]}
    where = " ".join(f'<a class="chip" href="{link("ontology", slug, node=n)}">{esc(label[n])}</a>' for n in f["nodes"] if n in label)
    ask = f'<div><span class="label">Ask</span>{esc(f["ask"])}</div>' if f["ask"] else ""
    return (f'<details class="find" id="{f["id"]}"{" open" if open_ else ""}><summary><b>{esc(f["title"])}</b><span class="num">{gbp(f["value"]) if f["value"] else ""}</span><span class="soft">{esc(f["detail"])}</span></summary>'
            f'<div class="body"><div><span class="label">Why it matters</span>{esc(f["why"])}</div>{ask}<div><span class="label">Evidence</span>{"".join(quote(slug, model, e) for e in f["evidence"])}</div>'
            f'<div>{where}</div></div></details>')


# ── Summary ──────────────────────────────────────────────────────────────────

def _summary(slug: str, model: dict, at: dict) -> None:
    metrics = [x for x in model["metrics"] if not x["id"].endswith("_days") or x["sql"]]
    html("".join(f'<div title="{esc(x["definition"])}"><dt>{esc(x["name"])}</dt><dd>{esc(x["display"])}</dd></div>' for x in metrics), "metrics", "dl")
    lens = at["lens"] if at["lens"] in LENSES else ""
    with ui.element("div").classes("cols").style("grid-template-columns: minmax(0,1fr) 370px; margin-top: 34px"):
        with ui.element("section"):
            count = {l: sum(f["lens"] == l for f in model["findings"]) for l in LENSES}
            chips = f'<a href="{link("summary", slug)}"{"" if lens else " aria-current=true"}>All {len(model["findings"])}</a>' + "".join(
                f'<a href="{link("summary", slug, lens=l)}"{" aria-current=true" if l == lens else ""}>{l} {n}</a>' for l, n in count.items() if n)
            html(f'<h2>Findings</h2><div class="filter">{chips}</div>' + (f'<p class="soft" style="margin-top:8px">{lens}: {LENSES[lens]}.</p>' if lens else ""))
            shown = [f for f in model["findings"] if not lens or f["lens"] == lens]
            for s, title in SEVERITY.items():
                fs = [f for f in shown if f["severity"] == s]
                if fs:
                    html(f'<div class="group"><i style="background:var(--{s})"></i><h3>{title}</h3><span class="soft">{len(fs)}</span></div><div>' + "".join(finding(slug, model, f) for f in fs) + "</div>")
        with ui.element("aside"):
            if model["statements"]:
                rows = "".join(f'<div class="say"><span>{esc(s["quote"]["text"])}</span><span><span class="verdict {s["verdict"]}">{s["verdict"].capitalize()}.</span> {esc(s["found"])}</span>'
                               f'<span class="soft" style="font-size:15px">{esc(s["quote"]["file"])}</span></div>' for s in sorted(model["statements"], key=lambda s: ["contradicted", "untested", "supported"].index(s["verdict"])))
                html(f"<h2>What the papers say, tested</h2>{rows}")
            facts = "".join(f"<tr><td class='soft'>{esc(f['label'])}</td><td>{esc(f['value'])}</td></tr>" for f in model["identity"]["facts"])
            sectors = ", ".join(f"{esc(s['sector'].lower())} {s['share']:.0%}" for s in model["identity"]["sectors"] if s["share"] >= .1)
            clues = ", ".join(map(esc, model["identity"]["sectors"][0]["words"]))
            html(f'<h2 style="margin-top:34px">Who they are</h2><table class="t" style="margin-top:6px">{facts}</table>'
                 f'<p class="soft" style="margin-top:12px">Sector weighed from the words in the files: {sectors}. Strongest clues: {clues}.</p>')


# ── Ontology ─────────────────────────────────────────────────────────────────

def _ontology(slug: str, model: dict, at: dict) -> None:
    graph = model["graph"]
    by = {n["id"]: n for n in graph["nodes"]}
    present = [t for t in NODE_TYPES if any(n["type"] == t for n in graph["nodes"])]
    state = {"focus": at["node"] if at["node"] in by else None, "types": set(present), "near": at["node"] in by}

    def pick(node: str | None) -> None:
        state["focus"] = node if node in by else None
        if not state["focus"]:
            state["near"] = near.value = False
        find.set_value(state["focus"])
        ui.run_javascript(f"history.replaceState(null, '', {json.dumps(link('ontology', slug, node=state['focus']).replace('&amp;', '&'))})")
        draw.refresh()
        side.refresh()

    def toggle(t: str, on: bool) -> None:
        (state["types"].add if on else state["types"].discard)(t)
        draw.refresh()

    with ui.row().classes("w-full items-center").style("gap: 18px"):
        find = ui.select({n["id"]: n["label"] for n in sorted(graph["nodes"], key=lambda n: n["label"].lower())}, value=state["focus"], label="Find something", with_input=True, clearable=True,
                         on_change=lambda e: pick(e.value) if e.value != state["focus"] else None).props("outlined dense bg-color=white").style("width: 280px")
        near = ui.checkbox("Only what it touches", value=state["near"], on_change=lambda e: (state.update(near=e.value), draw.refresh()))
        near.bind_enabled_from(find, "value", backward=bool)
        with ui.element("div").classes("legend"):
            for t in present:
                c = ui.checkbox(charts.LOOK[t][3], value=True, on_change=lambda e, t=t: toggle(t, e.value)).props(f'dense keep-color')
                c.style(f"--q-primary: {charts.LOOK[t][0]}")

    @ui.refreshable
    def draw() -> None:
        def clicked(e) -> None:
            if e.args.get("dataType") == "node":
                pick(e.args["name"])
        # Not on_point_click: it expects a value, and graph nodes have none.
        ui.echart(charts.ontology(graph, state["types"], state["focus"], state["near"])).on("chart:click", clicked, ["name", "dataType"]).style("height: 680px; width: 100%")

    @ui.refreshable
    def side() -> None:
        html(_node(slug, model, by.get(state["focus"])))

    with ui.element("div").classes("cols").style("grid-template-columns: minmax(0,1fr) 340px; gap: 0; margin-top: 14px").classes("cards"):
        draw()
        with ui.element("aside").classes("side").style("border-left: 1px solid var(--line); height: 100%; box-sizing: border-box"):
            side()
    html('<span><i></i>Stated in a file</span><span><i class="d"></i>Inferred by the profiler</span><span><i class="o"></i>Ambiguous, check it</span><span>Drag to move, scroll to zoom, click for detail</span>', "lines").style("margin-top: 10px")


def _node(slug: str, model: dict, n: dict | None) -> str:
    g = model["graph"]
    if not n:
        rows = "".join(f'<li><span class="dot" style="background:{charts.LOOK[t][0]}"></span><b>{charts.LOOK[t][3]}</b> {sum(x["type"] == t for x in g["nodes"])}<br><span class="soft">{NODE_TYPES[t]}</span></li>' for t in NODE_TYPES)
        return f'<h2>The business in {len(g["nodes"])} parts</h2><p class="soft" style="margin-top:6px">{len(g["edges"])} relations hold them together. Click any part to see what it means and where it comes from.</p><ul style="margin-top:12px">{rows}</ul>'
    by = {x["id"]: x for x in g["nodes"]}
    out = f'<span class="pill"><span class="dot" style="background:{charts.LOOK[n["type"]][0]}"></span>{n["type"].capitalize()}</span><h2 style="margin-top:4px">{esc(n["label"])}</h2><p style="margin-top:8px">{esc(n["summary"])}</p>'
    found = [f for f in model["findings"] if f["id"] in n["props"].get("findings", [])]
    if found:
        out += "<h3>Findings</h3><ul>" + "".join(f'<li><span class="dot" style="background:var(--{f["severity"]})"></span><a href="{link("summary", slug)}#{f["id"]}">{esc(f["title"])}</a></li>' for f in found) + "</ul>"
    rel: dict[str, list[str]] = {}
    for e in g["edges"]:
        if n["id"] in (e["source"], e["target"]):
            out_ = e["source"] == n["id"]
            other = by[e["target"] if out_ else e["source"]]
            sure = "" if e["confidence"] == "extracted" else f' <span class="soft">({e["confidence"]})</span>'
            rel.setdefault(e["relation"].capitalize() if out_ else INVERSE[e["relation"]], []).append(
                f'<a href="{link("ontology", slug, node=other["id"])}">{esc(other["label"])}</a>{sure}')
    for k, v in rel.items():
        out += f"<h3>{esc(k)}</h3><ul>" + "".join(f"<li>{x}</li>" for x in v[:14]) + (f"<li class='soft'>and {len(v) - 14} more</li>" if len(v) > 14 else "") + "</ul>"
    if n["props"].get("attributes"):
        out += "<h3>Attributes</h3><p>" + ", ".join(esc(a["name"]) for a in n["props"]["attributes"]) + "</p>"
    if n["evidence"]:
        out += "<h3>Evidence</h3>" + "".join(f'<div style="margin-top:8px">{quote(slug, model, e)}</div>' for e in n["evidence"][:6])
    return out


# ── Processes ────────────────────────────────────────────────────────────────

def _processes(slug: str, model: dict, at: dict) -> None:
    ps = model["processes"]
    if not ps:
        html("<h2>No process found in these files</h2><p style='margin-top:8px;max-width:70ch'>A process needs an event log (a case, a step and a time on each row) or a table with three or more dates that show progress, such as opened, decided and closed.</p>")
        return
    p = next((x for x in ps if x["id"] == at["process"]), max(ps, key=lambda x: x["cases"]))
    html("".join(f'<a href="{link("processes", slug, process=x["id"])}"{" aria-current=true" if x is p else ""}>{esc(x["name"])}</a>' for x in ps), "filter").style("margin-top: 0")
    file = next(d["file"] for d in model["datasets"] if d["id"] == p["dataset"])
    html(f'<h2>{esc(p["name"])}</h2><p style="margin-top:6px">{esc(p["purpose"])}. {plural(p["cases"], "case")}, typically {p["median_days"]:.0f} days, one in ten takes more than {p["p90_days"]:.0f}.</p>'
         f'<p class="soft" style="margin-top:4px">Rebuilt from {esc(p["source"])} in {esc(file)}, {p["first"]} to {p["last"]}.</p>').style("margin: 20px 0 14px")
    ui.echart(charts.process_map(p)).classes("cards").style(f"height: {300 if any(a['name'] not in p['variants'][0]['path'] for a in p['activities']) else 220}px; width: 100%")
    html("<span>Line width and numbers show how many times one step followed another. The filled step takes most of the time." + (" A dashed border marks a step the written procedure does not mention." if p["undocumented"] else "") + "</span>", "lines").style("margin-top: 8px")

    step = {a: k for k in p["checks"] for a in k["activities"]}
    rows = ""
    for a in p["activities"]:
        k = step.get(a["name"])
        said = "No procedure" if not p["document"] else "Not in the procedure" if not k else f"Skipped in {k['skipped']:,} of {k['reached']:,}" if k["skipped"] else "Followed"
        tone = ' style="color:var(--high);font-weight:600"' if k and k["reached"] and k["skipped"] / k["reached"] >= .02 else ""
        rows += (f'<tr><td><a href="{link("ontology", slug, node=_step_id(model, p["id"], a["name"]))}">{esc(a["name"])}</a></td><td class="r">{a["cases"]:,}</td><td style="white-space:nowrap"><span class="bar" style="width:{max(1, a["time_share"] * 130):.0f}px"></span><span class="num">{a["time_share"]:.0%}</span></td>'
                 f'<td class="r">{a["wait_days"]:.1f}</td><td>{esc(", ".join(a["roles"])) or "Not recorded"}</td><td{tone}>{said}</td></tr>')
    head = "<tr><th>Step</th><th class='r'>Cases</th><th>Share of elapsed time</th><th class='r'>Typical wait, days</th><th>Done by</th><th>Against the procedure</th></tr>"
    html(f'<h2>Where the time goes</h2><div class="scroll"><table class="t"><thead>{head}</thead><tbody>{rows}</tbody></table></div>').style("margin-top: 34px")

    with ui.element("div").classes("cols").style("grid-template-columns: minmax(0,1fr) minmax(0,1fr); margin-top: 38px"):
        paths = ""
        for v in p["variants"][:6]:
            seen: set[str] = set()
            steps = ""
            for i, x in enumerate(v["path"]):
                steps += ("<i>›</i>" if i else "") + f'<span{" class=again" if x in seen else ""}>{esc(x)}</span>'
                seen.add(x)
            paths += f'<div class="say"><span><b>{v["share"]:.0%}</b> <span class="soft">{plural(v["cases"], "case")}, typically {v["median_days"]:.0f} days</span></span><div class="path">{steps}</div></div>'
        html(f'<h2>Paths through the process</h2><p class="soft" style="margin-top:4px">{plural(p["variant_count"], "different path")}. The most common are below.</p>{paths}')
        mine = [f for f in model["findings"] if any(n == f"process:{p['id']}" or n.startswith(f"activity:{p['id']}.") for n in f["nodes"])]
        with ui.element("div"):
            html("<h2>Findings here</h2><div style='margin-top:12px'>" + ("".join(finding(slug, model, f) for f in mine) or "<p class='soft'>None.</p>") + "</div>")


def _step_id(model: dict, pid: str, name: str) -> str:
    return next((n["id"] for n in model["graph"]["nodes"] if n["id"].startswith(f"activity:{pid}.") and n["label"] == name), "")


# ── Data ─────────────────────────────────────────────────────────────────────

def _data(slug: str, model: dict, at: dict) -> None:
    sets = {d["id"]: d for d in model["datasets"]}
    if not sets:
        html("<h2>No tables in these files</h2><p style='margin-top:8px'>Add an Excel or CSV file to profile data.</p>")
        return
    here = at["dataset"] if at["dataset"] in sets else ""
    rows = ""
    for v in model["data_value"]:
        d = sets[v["dataset"]]
        what = d["concept"] and re.sub(r"(?<!^)([A-Z])", r" \1", d["concept"]).capitalize() or ("Event log" if d["is_log"] else "Not recognised")
        feeds = v["processes"] + [x for x in v["metrics"] if not x.startswith(tuple(v["processes"]) or ("\0",))]
        rows += (f'<tr{" aria-current=true" if d["id"] == here else ""}><td><a href="{link("data", slug, dataset=d["id"])}#table">{esc(d["name"].replace("_", " "))}</a><br><span class="soft" style="font-size:15px">{esc(d["file"])}</span></td>'
                 f'<td>{esc(what)}</td><td class="r">{d["rows"]:,}</td><td style="white-space:nowrap"><span class="meter"><i style="width:{v["ready"]:.0%}"></i></span><span class="num">{v["ready"]:.0%}</span></td><td class="r">{v["links"]}</td><td>{esc(", ".join(feeds)) or "<span class=soft>Nothing yet</span>"}</td></tr>')
    html('<h2>What the data is worth</h2><p class="soft" style="margin-top:6px;max-width:78ch">Ready to use is the average of four checks: values filled in, rows identified by a key, links that resolve, and a join to at least one other table.</p>'
         f'<div class="scroll"><table class="t" style="margin-top:12px"><thead><tr><th>Table</th><th>Holds</th><th class="r">Rows</th><th>Ready to use</th><th class="r">Joins</th><th>Feeds</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if here:
        d = sets[here]
        rows = "".join(f'<tr><td><code>{esc(c["name"])}</code></td><td>{esc(c["type"])}</td><td>{esc(c["meaning"])}</td><td class="r">{c["null_pct"] * (100 if c["null_pct"] <= 1 else 1):.0f}%</td><td class="r">{c["distinct"]:,}</td>'
                       f'<td>{"<span class=soft>Masked</span>" if c["personal"] else esc(" to ".join(x for x in (c["minimum"], c["maximum"]) if x) or ", ".join(c["samples"][:3]))}</td></tr>' for c in d["columns"])
        links = "".join(f'<li><code>{esc(k["column"])}</code> points at {esc(sets[k["to_dataset"]]["name"].replace("_", " "))}, {k["coverage"]:.0%} of values found{f", {plural(k['orphans'], 'row')} broken" if k["orphans"] else ""}</li>' for k in d["links"])
        broken = "".join(f"<li>{esc(b)}</li>" for b in d["contract"]["broken"])
        html(f'<h2>{esc(d["name"].replace("_", " "))}</h2>' + (f"<ul style='margin:8px 0;padding-left:20px;list-style:disc'>{links}</ul>" if links else "")
             + (f'<p style="margin-top:10px;font-weight:600;color:var(--high)">Breaks its contract</p><ul style="padding-left:20px;list-style:disc;margin:4px 0">{broken}</ul>' if broken else "")
             + f'<div class="scroll"><table class="t" style="margin-top:8px"><thead><tr><th>Column</th><th>Type</th><th>Meaning</th><th class="r">Empty</th><th class="r">Different values</th><th>Range or examples</th></tr></thead><tbody>{rows}</tbody></table></div>').style("margin-top:44px").props("id=table")
    rows = "".join(f'<tr><td><b>{esc(x["name"])}</b><br><span class="soft">{esc(x["definition"])}</span></td><td class="r" style="white-space:nowrap">{esc(x["display"])}</td><td>{f"<code>{esc(x["sql"])}</code>" if x["sql"] else "<span class=soft>Computed from the event log</span>"}</td></tr>' for x in model["metrics"])
    html(f'<h2>Semantic layer</h2><p class="soft" style="margin-top:6px;max-width:78ch">One definition for each figure. The SQL runs on the exported KiroGraph database, so a person, a report and an agent get the same answer.</p>'
         f'<div class="scroll"><table class="t" style="margin-top:12px"><thead><tr><th>Metric</th><th class="r">Value</th><th>SQL</th></tr></thead><tbody>{rows}</tbody></table></div>').style("margin-top:48px")


# ── Documents ────────────────────────────────────────────────────────────────

def _documents(slug: str, model: dict, at: dict) -> None:
    docs = model["documents"]
    if not docs:
        html("<h2>No documents in these files</h2><p style='margin-top:8px'>Add PDF or Word files to read contracts and procedures.</p>")
        return
    d = next((x for x in docs if x["id"] == at["doc"]), max(docs, key=lambda x: sum(c["severity"] == "high" for c in x["clauses"])))
    with ui.element("div").classes("cols").style("grid-template-columns: 310px minmax(0,1fr); gap: 28px"):
        html("".join(f'<a href="{link("documents", slug, doc=x["id"])}"{" aria-current=true" if x is d else ""}>{esc(x["title"])}<small>{esc(x["type"])}{", " + plural(n, "clause") if (n := len([c for c in x["clauses"] if c["severity"] != "info"])) else ""}</small></a>' for x in docs), "list cards", "nav")
        names = ", ".join(esc(p["name"]) + (f' <span class="soft">({esc(p["role"])})</span>' if p["role"] else "") for p in d["parties"])
        body = f'<h2>{esc(d["title"])}</h2><p class="soft" style="margin-top:4px">{esc(d["file"])}{", " + plural(d["pages"], "page") if d["pages"] else ""}</p>' + (f'<p style="margin-top:10px">{names}</p>' if names else "")
        notes = {}
        for c in d["clauses"]:
            for q in c["quotes"]:
                notes.setdefault(q["text"], []).append(c)
        for s in d["sections"]:
            text, mine = esc(s["text"]), []
            for said, cs in notes.items():
                if esc(said) in text:
                    text = text.replace(esc(said), f'<mark class="{cs[0]["severity"]}">{esc(said)}</mark>')
                    mine += [c for c in cs if c not in mine]
            tags = "".join(f'<span class="note {c["severity"]}"><b>{esc(c["name"])}.</b> {esc(c["why"])}</span>' for c in mine if c["severity"] != "info")
            steps = "" if not s["steps"] or s["steps"][0] in s["text"] else "<ol>" + "".join(f"<li>{esc(x)}</li>" for x in s["steps"]) + "</ol>"
            body += f'<section><h3>{esc(s["heading"])}</h3><p>{text}</p>{steps}{tags}</section>'
        if not d["sections"]:
            body += '<section><p>This file is a scan with no readable text. Run it through OCR and load it again. Until then nobody has checked what it says.</p></section>'
        html(body, "sheet cards", "article")


# ── Agents ───────────────────────────────────────────────────────────────────

def _agents(slug: str, model: dict, at: dict) -> None:
    g = model["graph"]
    sym = {n["id"]: n["symbol"] for n in g["nodes"]}
    found = [n for f in model["findings"] for n in f["nodes"] if n in sym]
    step = next((n for n in found if n.startswith("activity:")), next((n for n in sym if n.startswith("activity:")), None))
    concept = next((n for n in found if n.startswith("concept:")), next((n for n in sym if n.startswith("concept:")), None))
    clause = next((f for f in model["findings"] if f["lens"] == "Contracts"), None)
    label = {n["id"]: n["label"] for n in g["nodes"]}
    asks: list[tuple[str, str, dict]] = []
    if step:
        asks += [(f"What is {label[step]}?", "kirograph_node", {"symbol": sym[step], "detail": "full"}), (f"What comes before {label[step]}?", "kirograph_callers", {"symbol": sym[step]})]
    if concept:
        asks.append((f"What depends on {label[concept]}?", "kirograph_impact", {"symbol": sym[concept], "depth": 1}))
    party = next((n for n in found if n.startswith("party:")), None)
    if party and step:
        asks.append((f"How is {label[party]} connected to {label[step]}?", "kirograph_path", {"from": sym[party], "to": sym[step]}))
    if clause:
        word = clause["title"].split(":")[0].lower()
        asks += [(f"Findings about {word}", "kirograph_mem_search", {"query": word}), (f"Where do the documents mention {word}?", "kirograph_docs_search", {"query": word})]
    asks.append(("Which parts are most connected?", "kirograph_hotspots", {"limit": 8}))

    async def ask(title: str, tool: str, args: dict) -> None:
        heading.set_content(f'<h3>{esc(title)}</h3><p style="margin:4px 0 10px"><code>{tool} {esc(json.dumps(args, ensure_ascii=False))}</code></p>')
        answer.set_content('<pre class="out">Asking KiroGraph…</pre>')
        ok, text = await kiro.call(slug, tool, args)
        answer.set_content(f'<pre class="out" role="status">{esc(text)}</pre>')

    async def free() -> None:
        q = (box.value or "").strip()
        if q:
            await ask(q, "kirograph_context", {"task": kiro.vocabulary(model, q)})

    with ui.element("div").classes("cols").style("grid-template-columns: 380px minmax(0,1fr)"):
        with ui.element("div"):
            html("<h2>Ask KiroGraph</h2><p class='soft' style='margin:6px 0 14px'>The ontology is stored in a KiroGraph database. These are live calls to its own tools, so the answer is exactly what an agent gets.</p>")
            with ui.row().classes("w-full no-wrap items-center").style("gap:8px"):
                box = ui.input("Ask in your own words", placeholder="Who approves purchase orders?").props("outlined dense bg-color=white").classes("flex-grow").on("keydown.enter", free)
                button("Ask", free)
            with ui.element("div").classes("list cards asks").style("margin-top:14px"):
                for title, tool, args in asks:
                    ui.button(title, on_click=lambda t=title, k=tool, a=args: ask(t, k, a)).props("flat no-caps align=left color=black").classes("w-full").style("border-bottom:1px solid var(--line);border-radius:0")
        with ui.element("div"):
            heading, answer = html(""), html("")
    ui.timer(.1, lambda: ask(*asks[0]), once=True)

    n = len(g["nodes"])
    html(f'''<h2>Give it to an agent</h2>
<p style="margin:8px 0 12px;max-width:78ch">Any tool that speaks MCP can use this business as context. Add this to its MCP settings while the app is running:</p>
<pre class="out">{esc(json.dumps({"mcpServers": {"business": {"command": "docker", "args": ["compose", "-f", "/path/to/Semantic-onthology-profiling/docker-compose.yml", "exec", "-T", "kirograph", "kirograph", "serve", "--mcp", "--path", f"/workspace/matters/{slug}/pack"]}}}, indent=2))}</pre>
<p style="margin:22px 0 12px;max-width:78ch">Or take the pack with you. It holds {n} nodes and {len(g["edges"])} relations as a KiroGraph database, with the same content as Markdown, CSV, data contracts, JSON and RDF. Personal columns and user IDs are masked.</p>''').style("margin-top:48px")
    button("Download the KiroGraph pack", lambda: ui.navigate.to(f"/pack/{slug}.zip"))
