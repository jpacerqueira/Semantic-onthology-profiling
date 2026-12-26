"""Page 1: bring the files of a deal and profile them."""

from __future__ import annotations

from nicegui import events, ui

from .. import store
from ..analysis import plural
from ..pipeline import STAGES
from .theme import button, esc, header, html

KINDS = {"xlsx": "Excel", "xlsm": "Excel", "csv": "CSV", "tsv": "CSV", "pdf": "PDF", "docx": "Word"}


def size(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} kB"


def page(m: store.Matter | None) -> None:
    header("load", m)
    with ui.element("main").classes("wrap"):
        if m is None:
            return _welcome()
        with ui.element("div").classes("panel"):
            with ui.row().classes("w-full items-end justify-between"):
                html(f'<h1>{esc(m.name)}</h1><p class="soft" style="margin-top:6px">Add the files the seller sent. They stay on this machine.</p>')
                button("Delete matter", lambda: _delete(m), "bare")
            with ui.element("div").classes("cols").style("grid-template-columns: minmax(0,1fr) 350px; margin-top: 26px"):
                with ui.element("div"):
                    _upload(m)
                    files(m)
                with ui.element("aside"):
                    progress(m)


def _welcome() -> None:
    def sample() -> None:
        ui.navigate.to(f"/?matter={store.load_sample().slug}")

    with ui.element("div").classes("panel").style("max-width: 660px; padding-top: 72px"):
        html("<h1>Profile a business from its own files</h1>"
             '<p style="margin-top:14px;font-size:18px">Load the spreadsheets, contracts and procedures of an acquisition target. '
             "The profiler works out what the business is, how its processes really run, and which statements its own data contradicts.</p>")
        with ui.row().style("margin-top: 26px; gap: 12px"):
            button("Open the sample deal", sample)
            from .theme import _new_matter
            button("Start a new matter", _new_matter, "quiet")
        html('<p class="soft" style="margin-top:18px">The sample is THE-ACME-CORP-LTD, a fictitious springs and anvils manufacturer with 13 files.</p>')


def _upload(m: store.Matter) -> None:
    async def take(e: events.UploadEventArguments) -> None:
        try:
            name = store.safe_name(e.file.name)
        except ValueError as err:
            ui.notify(str(err), type="negative", timeout=8000, multi_line=True)
            return
        await e.file.save(m.sources / name)
        files.refresh()
        progress.refresh()

    with ui.element("div").classes("drop"):
        up = ui.upload(label="Drop Excel, CSV, PDF or Word files here", multiple=True, auto_upload=True, on_upload=take, max_file_size=store.MAX_FILE,
                       on_rejected=lambda: ui.notify(f"Files can be up to {store.MAX_FILE // 1024 ** 2} MB.", type="negative"))
        up.props('flat hide-upload-btn accept=".xlsx,.xlsm,.csv,.tsv,.pdf,.docx"')


def _result(f: dict, model: dict) -> str:
    tables = [d for d in model["datasets"] if d["file"] == f["file"]]
    doc = next((d for d in model["documents"] if d["file"] == f["file"]), None)
    if f["status"] != "read":
        return f'<span style="color:var(--medium)">{esc(f["note"])}</span>'
    parts = []
    if doc:
        parts.append(f"{doc['type']}, {plural(len(doc['sections']), 'section')}")
    if tables:
        parts.append(f"{plural(len(tables), 'table')}, {plural(sum(t['rows'] for t in tables), 'row')}")
    return esc(". ".join(parts)) or "Read"


@ui.refreshable
def files(m: store.Matter) -> None:
    paths, model = m.files(), m.model()
    if not paths:
        return
    seen = {f["file"]: f for f in model["files"]} if model else {}
    done_at = (m.path / "model.json").stat().st_mtime if model else 0

    def drop(p) -> None:
        p.unlink(missing_ok=True)
        files.refresh()
        progress.refresh()

    html(f"<h2>{plural(len(paths), 'file')}</h2>").style("margin: 30px 0 6px")
    with ui.element("div").classes("cards"):
        for p in paths:
            known = seen.get(p.name) if p.stat().st_mtime <= done_at else None
            with ui.element("div").style("display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center;padding:9px 8px 9px 16px;border-bottom:1px solid var(--line)"):
                html(f'<div style="font-weight:550;overflow-wrap:anywhere">{esc(p.name)}</div><div class="soft">{KINDS.get(p.suffix[1:].lower(), "File")}, {size(p.stat().st_size)}. '
                     f'{_result(known, model) if known else "Not profiled yet."}</div>')
                ui.button(icon="close", on_click=lambda p=p: drop(p)).props(f'flat round dense color=grey-7 aria-label="Remove {esc(p.name)}"')


@ui.refreshable
def progress(m: store.Matter) -> None:
    job, model = store.job(m.slug), m.model()
    if store.running(m.slug):
        html("<h2>Profiling</h2>")
        steps = html("", "", "div").style("margin-top: 14px")

        def tick() -> None:
            rows = "".join(f'<li class="{"past" if i < job.stage else "now" if i == job.stage else ""}">{s}</li>' for i, s in enumerate(STAGES))
            steps.set_content(f'<ol class="stages">{rows}</ol><p class="soft" style="margin-top:12px;overflow-wrap:anywhere" role="status">{esc(job.note)}</p>')
            if job.done:
                timer.cancel()
                files.refresh()
                progress.refresh()

        timer = ui.timer(.2, tick)
        return

    def start() -> None:
        store.process(m)
        progress.refresh()

    if job and job.error:
        html(f'<h2>Profiling stopped</h2><p style="margin:8px 0 16px">{esc(job.error)}</p>')
    elif model:
        high = sum(f["severity"] == "high" for f in model["findings"])
        html(f"<h2>{esc(model['identity']['name'] or 'The business has no clear name')}</h2>"
             f'<p style="margin-top:8px">{esc(model["identity"]["sector"])}. {plural(len(model["processes"]), "process", "processes")} and {plural(len(model["findings"]), "finding")}, {high} of them serious.</p>'
             f'<p class="soft" style="margin-top:6px">{plural(len(model["files"]), "file")} read in {model["seconds"]} seconds.</p>')
        if m.stale():
            html('<p style="margin-top:10px;color:var(--medium)">The files have changed since then. Profile them again.</p>')
        with ui.column().style("margin-top:18px;gap:10px"):
            button("Open the business profile", lambda: ui.navigate.to(f"/profile?matter={m.slug}"), "quiet" if m.stale() else "main")
            button("Profile again", start, "main" if m.stale() else "bare")
        return
    else:
        html("<h2>Ready to profile</h2><p class=\"soft\" style=\"margin:8px 0 16px\">" + ("This takes a few seconds." if m.files() else "Add at least one file first.") + "</p>")
    b = button("Profile these files", start)
    if not m.files():
        b.disable()


def _delete(m: store.Matter) -> None:
    def go() -> None:
        try:
            store.delete(m)
        except ValueError as e:
            ui.notify(str(e), type="negative")
            return
        ui.navigate.to("/")

    with ui.dialog(value=True) as d, ui.card():
        ui.label(f"Delete {m.name}?").classes("text-lg font-semibold")
        ui.label("Its files, profile and KiroGraph pack are removed from this machine.")
        with ui.row().classes("w-full justify-end"):
            button("Keep it", d.close, "bare")
            ui.button("Delete matter", on_click=go).props("no-caps unelevated color=negative")
