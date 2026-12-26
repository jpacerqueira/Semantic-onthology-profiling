"""Run the app: python -m profiler.ui"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi.responses import JSONResponse, Response
from nicegui import app, ui

from .. import store
from ..pack import zip_pack
from . import load, profile

app.add_static_files("/static", str(Path(__file__).parent / "static"))


def current(slug: str | None) -> store.Matter | None:
    """The matter asked for, or the most recent one."""
    if slug:
        return store.get(slug)
    return next(iter(store.all_matters()), None)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/pack/{slug}.zip")
def pack(slug: str) -> Response:
    m = store.get(slug)
    if not m or not (m.path / "pack").exists():
        return JSONResponse({"error": "This matter has not been profiled yet"}, status_code=404)
    return Response(zip_pack(m.path / "pack"), media_type="application/zip", headers={"content-disposition": f'attachment; filename="{slug}-kirograph-pack.zip"'})


@ui.page("/", title="Load files · Business Profiler")
def load_page(matter: str = "") -> None:
    load.page(current(matter))


@ui.page("/profile", title="Business profile · Business Profiler")
def profile_page(matter: str = "", tab: str = "summary", node: str = "", lens: str = "", process: str = "", dataset: str = "", doc: str = "") -> None:
    profile.page(current(matter), tab, node=node, lens=lens, process=process, dataset=dataset, doc=doc)


ui.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), title="Business Profiler", favicon="⚖️", show=False, reload=False)
