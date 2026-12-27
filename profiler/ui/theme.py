"""Look, shared layout and small HTML helpers."""

from __future__ import annotations

from html import escape as esc
from urllib.parse import urlencode

from nicegui import ui

from .. import store

FIRM = "The Law M&A Experts LLP"

CSS = """
@font-face { font-family: "Atkinson Next"; src: url(/static/atkinson-hyperlegible-next-latin-wght-normal.woff2) format("woff2"); font-weight: 200 800; font-display: swap; }
:root { --ink:#16211d; --soft:#52615b; --line:#d5dedA; --page:#f3f6f5; --card:#fff; --green:#14573f; --tint:#e4eeea; --high:#a92a1f; --medium:#8a5200; --low:#52615b; }
body, .q-field, .q-btn, .q-menu, .q-dialog { font-family: "Atkinson Next", system-ui, sans-serif; }
body { background: var(--page); color: var(--ink); font-size: 16px; line-height: 1.5; }
.nicegui-content { padding: 0; gap: 0; display: block; }
a { color: var(--green); text-underline-offset: 3px; }
:focus-visible { outline: 3px solid #5aa88a; outline-offset: 2px; border-radius: 3px; }
h1, h2, h3 { font-weight: 650; line-height: 1.2; margin: 0; letter-spacing: -.01em; text-wrap: balance; }
h1 { font-size: 32px; } h2 { font-size: 21px; } h3 { font-size: 17px; }
p { margin: 0; } .soft { color: var(--soft); } .num { font-variant-numeric: tabular-nums; }
.wrap { max-width: 1320px; margin: 0 auto; padding: 0 32px; width: 100%; box-sizing: border-box; }

.top { background: var(--green); color: #fff; }
.top .wrap { display: flex; align-items: center; gap: 28px; min-height: 60px; flex-wrap: wrap; }
.top a { color: #fff; text-decoration: none; } .brand { font-weight: 650; font-size: 17px; } .brand span { font-weight: 400; opacity: .8; margin-left: 8px; }
.pages { display: flex; gap: 4px; align-self: stretch; } .pages a { display: flex; align-items: center; padding: 0 14px; min-height: 60px; }
.pages a:hover { background: #ffffff14; } .pages a[aria-current] { background: #0c3d2c; font-weight: 600; }
.top .right { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.top .q-field { min-width: 210px; } .top .q-field__native, .top .q-field__append, .top .q-field__label { color: #fff !important; }
.top .q-field--outlined .q-field__control:before { border-color: #ffffff70; }

.tabs { display: flex; gap: 26px; border-bottom: 1px solid var(--line); margin-top: 22px; overflow-x: auto; }
.tabs a { padding: 10px 0 11px; text-decoration: none; color: var(--soft); white-space: nowrap; border-bottom: 3px solid transparent; margin-bottom: -1px; }
.tabs a:hover { color: var(--ink); } .tabs a[aria-current] { color: var(--ink); font-weight: 600; border-color: var(--green); }
.panel { padding: 28px 0 72px; }
.cols { display: grid; gap: 44px; align-items: start; } .cols > * { min-width: 0; }
.cards { background: var(--card); border: 1px solid var(--line); border-radius: 8px; }

.facts { display: flex; flex-wrap: wrap; gap: 6px 30px; margin: 12px 0 0; } .facts div { display: flex; gap: 8px; } .facts dt { color: var(--soft); } .facts dd { margin: 0; font-weight: 550; }
.metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); margin: 0; border-block: 1px solid var(--line); }
.metrics div { padding: 14px 16px 14px 0; display: flex; flex-direction: column; justify-content: space-between; } .metrics dt { color: var(--soft); font-size: 15px; } .metrics dd { margin: 2px 0 0; font-size: 25px; font-weight: 650; letter-spacing: -.02em; }

.filter { display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0 4px; }
.filter a, .chip { display: inline-block; padding: 4px 12px; border: 1px solid var(--line); border-radius: 99px; text-decoration: none; color: var(--ink); background: var(--card); font-size: 15px; }
.filter a[aria-current] { background: var(--ink); border-color: var(--ink); color: #fff; } .filter a:hover:not([aria-current]) { border-color: var(--green); }
.group { display: flex; align-items: baseline; gap: 10px; margin: 26px 0 8px; } .group i { width: 10px; height: 10px; border-radius: 50%; align-self: center; }
details.find { background: var(--card); border: 1px solid var(--line); margin-top: -1px; } .find:first-of-type { border-radius: 8px 8px 0 0; } .find:last-of-type { border-radius: 0 0 8px 8px; }
.find summary { display: grid; grid-template-columns: 1fr auto 18px; gap: 2px 16px; padding: 13px 16px; cursor: pointer; list-style: none; } .find summary::-webkit-details-marker { display: none; }
.find summary:hover { background: #f8faf9; } .find summary b { font-weight: 600; } .find summary .soft { grid-column: 1; } .find summary .num { font-weight: 600; }
.find summary:after { content: ""; width: 8px; height: 8px; border: solid var(--soft); border-width: 0 2px 2px 0; transform: rotate(45deg); grid-column: 3; grid-row: 1; margin: 6px 4px; } .find[open] summary:after { transform: rotate(225deg); margin-top: 10px; }
.find .body { padding: 2px 16px 18px; display: grid; gap: 12px; max-width: 78ch; }
.quote { border-left: 3px solid var(--line); padding-left: 12px; } .quote q { quotes: none; } .quote .soft { font-size: 15px; display: block; }
.label { font-weight: 600; display: block; }

table.t { width: 100%; border-collapse: collapse; } .t th { text-align: left; font-weight: 600; color: var(--soft); font-size: 15px; padding: 8px 14px 8px 0; border-bottom: 1px solid var(--ink); vertical-align: bottom; }
.t td { padding: 10px 14px 10px 0; border-bottom: 1px solid var(--line); vertical-align: top; } .t .r { text-align: right; font-variant-numeric: tabular-nums; } .t tr[aria-current] td { background: var(--tint); } .scroll { overflow-x: auto; }
.bar { display: inline-block; height: 9px; background: var(--green); border-radius: 2px; vertical-align: middle; margin-right: 8px; min-width: 2px; } .bar.off { background: #d99a3a; }
.meter { width: 90px; height: 8px; background: var(--line); border-radius: 4px; display: inline-block; overflow: hidden; margin-right: 8px; vertical-align: middle; } .meter i { display: block; height: 100%; background: var(--green); }
.verdict { font-weight: 600; white-space: nowrap; } .supported { color: var(--green); } .contradicted { color: var(--high); } .untested { color: var(--soft); }
.say { padding: 14px 0; border-bottom: 1px solid var(--line); display: grid; gap: 4px; }
code, pre { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: 14px; } pre.out { background: #101b17; color: #dce9e3; padding: 16px 18px; border-radius: 8px; overflow: auto; margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.55; }

.list a { display: block; padding: 10px 14px; text-decoration: none; color: var(--ink); border-bottom: 1px solid var(--line); } .list a:last-child { border: 0; } .list a:hover { background: #f8faf9; } .list a[aria-current] { background: var(--tint); } .list small { display: block; color: var(--soft); font-size: 14.5px; }
.sheet { padding: 40px 48px 56px; } .sheet section { margin-top: 26px; } .sheet section p { max-width: 70ch; margin-top: 8px; white-space: pre-line; } .sheet mark { background: #fbe6b8; color: inherit; padding: 1px 0; } .sheet mark.high { background: #f9d3cc; }
.note { display: block; margin: 8px 0 0 0; font-size: 15px; padding-left: 12px; border-left: 3px solid #d9a441; max-width: 70ch; } .note.high { border-color: var(--high); }
.path { display: flex; flex-wrap: wrap; gap: 4px 6px; align-items: center; font-size: 15px; } .path span { padding: 2px 9px; border-radius: 4px; background: var(--tint); } .path span.again { background: #f6e2bd; } .path i { color: var(--soft); font-style: normal; }

.drop .q-uploader { width: 100%; box-shadow: none; background: transparent; border: 2px dashed #9db3aa; border-radius: 10px; max-height: none; } .drop .q-uploader__header { background: transparent; color: var(--ink); } .drop .q-uploader__subtitle { display: none; } .drop .q-uploader__title { font-size: 16px; } .drop .q-uploader__list { min-height: 88px; }
.stages { display: grid; gap: 7px; padding: 0; margin: 0; list-style: none; } .stages li { color: var(--soft); display: flex; gap: 10px; } .stages li:before { content: ""; width: 10px; height: 10px; border-radius: 50%; border: 2px solid #9db3aa; margin-top: 6px; flex: none; box-sizing: border-box; }
.stages .past { color: var(--ink); } .stages .past:before { background: var(--green); border-color: var(--green); } .stages .now { color: var(--ink); font-weight: 600; } .stages .now:before { border-color: var(--green); }
.legend { display: flex; flex-wrap: wrap; gap: 2px 14px; } .legend .q-checkbox__label { font-size: 15px; } .lines { display: flex; gap: 18px; font-size: 14.5px; color: var(--soft); flex-wrap: wrap; } .lines i { display: inline-block; width: 26px; border-top: 2px solid #6d7d76; vertical-align: middle; margin-right: 6px; } .lines .d { border-top-style: dashed; } .lines .o { border-top-style: dotted; }
.side { padding: 18px 20px 22px; max-height: 720px; overflow: auto; } .side ul { list-style: none; margin: 4px 0 0; padding: 0; } .side li { padding: 4px 0; } .side h3 { margin-top: 18px; } .dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-right: 7px; }
.asks .q-btn__content { justify-content: flex-start; text-align: left; } .pill { font-size: 14px; color: var(--soft); }
@media (max-width: 1000px) { .cols { grid-template-columns: 1fr !important; } .wrap { padding: 0 18px; } .sheet { padding: 24px 20px; } .side { max-height: none; } }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
"""


def link(tab: str, matter: str, **params) -> str:
    return "/profile?" + esc(urlencode({"matter": matter, "tab": tab, **{k: v for k, v in params.items() if v}}))


def html(content: str, classes: str = "", tag: str = "div") -> ui.html:
    """Trusted markup. Everything that came from a file goes through esc() first."""
    return ui.html(content, sanitize=False, tag=tag).classes(classes)


def button(text: str, on_click=None, kind: str = "main", **kw) -> ui.button:
    look = {"main": "unelevated color=primary", "quiet": "outline color=primary", "bare": "flat color=primary"}[kind]
    return ui.button(text, on_click=on_click, **kw).props(f"no-caps {look}")


def header(page: str, m: store.Matter | None) -> None:
    ui.colors(primary="#14573f", negative="#a92a1f")
    ui.add_css(CSS)
    q = f"?matter={m.slug}" if m else ""
    with ui.element("header").classes("top"), ui.element("div").classes("wrap"):
        html(f'<a href="/">{esc(FIRM)}<span>Business Profiler</span></a>', "brand")
        cur = lambda p: ' aria-current="page"' if p == page else ""
        html(f'<a href="/{q}"{cur("load")}>Load files</a><a href="/profile{q}"{cur("profile")}>Business profile</a>', "pages", "nav")
        with ui.element("div").classes("right"):
            matters = store.all_matters()
            if matters:
                here = "/" if page == "load" else "/profile"
                ui.select({x.slug: x.name for x in matters}, value=m.slug if m else None, label="Matter",
                          on_change=lambda e: ui.navigate.to(f"{here}?matter={e.value}")).props("outlined dense dark options-dense")
            ui.button("New matter", on_click=_new_matter).props("flat no-caps color=white")


def _new_matter() -> None:
    with ui.dialog(value=True) as d, ui.card().classes("w-96"):
        ui.label("New matter").classes("text-lg font-semibold")
        name = ui.input("Project or company name").props("outlined autofocus").classes("w-full")

        def go() -> None:
            if not (name.value or "").strip():
                name.props("error error-message='Give the matter a name'")
                return
            ui.navigate.to(f"/?matter={store.create(name.value).slug}")

        name.on("keydown.enter", go)
        with ui.row().classes("w-full justify-end"):
            button("Cancel", d.close, "bare")
            button("Create matter", go)
