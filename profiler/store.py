"""Matters on disk. One folder each: sources/, model.json and pack/."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import pipeline
from .ingest import ACCEPTED

ROOT = Path(os.environ.get("WORKSPACE", "/workspace")) / "matters"
SAMPLE = Path(__file__).parent.parent / "samples" / "THE-ACME-CORP-LTD"
MAX_FILE = 100 * 1024 * 1024
_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,80}")


@dataclass
class Job:
    stage: int = 0
    note: str = ""
    error: str = ""
    done: bool = False


@dataclass
class Matter:
    slug: str
    name: str
    path: Path = field(repr=False)

    @property
    def sources(self) -> Path:
        return self.path / "sources"

    def files(self) -> list[Path]:
        return sorted(p for p in self.sources.iterdir() if p.is_file() and not p.name.startswith("."))

    def model(self) -> dict | None:
        return _read(self.path / "model.json")

    def stale(self) -> bool:
        """Files were added, replaced or removed after the last run."""
        m, f = self.model(), self.path / "model.json"
        return bool(m) and ({x["file"] for x in m["files"]} != {p.name for p in self.files()} or any(p.stat().st_mtime > f.stat().st_mtime for p in self.files()))


_cache: dict[Path, tuple[float, dict]] = {}
_jobs: dict[str, Job] = {}
_lock = threading.Lock()


def _read(path: Path) -> dict | None:
    if not path.exists():
        return None
    stamp = path.stat().st_mtime
    if path not in _cache or _cache[path][0] != stamp:
        _cache[path] = (stamp, json.loads(path.read_text()))
    return _cache[path][1]


def all_matters() -> list[Matter]:
    ROOT.mkdir(parents=True, exist_ok=True)
    found = [m for p in ROOT.iterdir() if p.is_dir() and (m := get(p.name))]
    return sorted(found, key=lambda m: -(m.path / "matter.json").stat().st_mtime)


def get(slug: str | None) -> Matter | None:
    if not slug or not _SLUG.fullmatch(slug):
        return None
    info = _read(ROOT / slug / "matter.json")
    return Matter(slug, info["name"], ROOT / slug) if info else None


def create(name: str) -> Matter:
    name = " ".join(name.split())[:80]
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "matter"
    slug, n = base, 2
    while (ROOT / slug).exists():
        slug, n = f"{base}-{n}", n + 1
    (ROOT / slug / "sources").mkdir(parents=True)
    (ROOT / slug / "matter.json").write_text(json.dumps({"name": name, "created": time.strftime("%Y-%m-%d")}))
    return get(slug)


def delete(m: Matter) -> None:
    if running(m.slug):
        raise ValueError("This matter is being processed. Try again when it has finished.")
    shutil.rmtree(m.path)
    _jobs.pop(m.slug, None)


def load_sample() -> Matter:
    m = create("Project Anvil")
    for p in SAMPLE.iterdir():
        shutil.copyfile(p, m.sources / p.name)
    return m


def safe_name(name: str) -> str:
    """The file's own name with nothing that could leave the folder. Raises ValueError with a message for the user."""
    name = re.sub(r"[\x00-\x1f<>:\"|?*]", "", re.split(r"[\\/]", name)[-1]).strip().lstrip(".~$")
    ext = Path(name).suffix.lower()
    if ext not in ACCEPTED or not Path(name).stem:
        hint = {".xls": " Save it as .xlsx first.", ".doc": " Save it as .docx first."}.get(ext, "")
        raise ValueError(f"{name or 'This file'} is not an Excel, CSV, PDF or Word file the profiler can read.{hint}")
    return name[-180:]


def job(slug: str) -> Job | None:
    return _jobs.get(slug)


def running(slug: str) -> bool:
    j = _jobs.get(slug)
    return bool(j and not j.done)


def process(m: Matter) -> Job:
    """Start profiling in the background. A second call while it runs returns the same job."""
    with _lock:
        if running(m.slug):
            return _jobs[m.slug]
        j = _jobs[m.slug] = Job()

    def work() -> None:
        try:
            pipeline.run(m.sources, m.path, m.name, lambda i, note: (setattr(j, "stage", i), setattr(j, "note", note)))
        except Exception as e:      # shown to the user, and logged for whoever runs the app
            j.error = str(e) if isinstance(e, ValueError) else f"The profiler stopped: {type(e).__name__}. The container log has the details."
            import traceback
            traceback.print_exc()
        j.done = True

    threading.Thread(target=work, daemon=True).start()
    return j
