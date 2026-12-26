"""Read Excel, CSV, PDF and Word files into two shapes: tables and documents."""

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median

import pandas as pd

ACCEPTED = {".xlsx", ".csv", ".pdf", ".docx"}


@dataclass
class TableSource:
    file: str
    name: str            # sheet name, file stem, or "<file> table 1"
    frame: pd.DataFrame
    origin: str          # xlsx | csv | pdf-table


@dataclass
class Section:
    heading: str
    text: str
    page: int | None = None
    steps: list[str] = field(default_factory=list)


@dataclass
class DocSource:
    file: str
    title: str
    kind: str            # pdf | docx
    sections: list[Section]
    pages: int | None = None

    @property
    def text(self) -> str:
        return "\n".join(f"{s.heading}\n{s.text}" for s in self.sections)


@dataclass
class FileReport:
    file: str
    kind: str
    size: int
    sha256: str
    status: str = "read"     # read | needs_ocr | failed
    note: str = ""
    tables: list[TableSource] = field(default_factory=list)
    docs: list[DocSource] = field(default_factory=list)


def read_file(path: Path) -> FileReport:
    data = path.read_bytes()
    kind = path.suffix.lower().lstrip(".")
    rep = FileReport(path.name, kind, len(data), hashlib.sha256(data).hexdigest())
    try:
        {"xlsx": _excel, "csv": _csv, "pdf": _pdf, "docx": _docx}[kind](path, rep)
    except KeyError:
        rep.status, rep.note = "failed", f"{path.suffix or 'This'} files are not supported. Use xlsx, csv, pdf or docx."
    except Exception as exc:  # one bad file must not stop the matter
        rep.status, rep.note = "failed", f"Could not be opened: {type(exc).__name__}: {exc}"
    return rep


# ── Tables ───────────────────────────────────────────────────────────────────

def _find_header(raw: pd.DataFrame) -> int:
    """Row that looks like column titles: the first of the fullest text rows (skips report titles)."""
    head = raw.head(15)
    filled = head.notna().sum(axis=1)
    need = max(2, filled.max() * 0.8)
    for i, row in head.iterrows():
        cells = [c for c in row if pd.notna(c)]
        if len(cells) >= need and all(isinstance(c, str) for c in cells) and len(set(cells)) == len(cells):
            return int(i)
    return 0


def _tidy(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    if raw.empty:
        return raw
    h = _find_header(raw)
    cols, seen = [], {}
    for j, c in enumerate(raw.iloc[h]):
        name = str(c).strip() if pd.notna(c) and str(c).strip() else f"column_{j + 1}"
        seen[name] = seen.get(name, 0) + 1
        cols.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    df = raw.iloc[h + 1:].copy()
    df.columns = cols
    return _types(df.dropna(how="all").reset_index(drop=True))


_ISO_OR_UK = re.compile(r"^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?|^\d{1,2}[/.]\d{1,2}[/.]\d{4}")


def _types(df: pd.DataFrame) -> pd.DataFrame:
    """Give each column one type. Identifiers with leading zeros stay text."""
    for c in df.columns:
        s = df[c]
        vals = s.dropna()
        if vals.empty:
            continue
        if all(hasattr(v, "year") for v in vals):
            df[c] = pd.to_datetime(s, errors="coerce")
            continue
        text = vals.astype(str).str.strip()
        if text.str.match(_ISO_OR_UK).mean() > 0.9:
            uk = text.str.match(r"^\d{1,2}[/.]").mean() > 0.5
            parsed = pd.to_datetime(s.astype("object").where(s.notna(), None), errors="coerce", dayfirst=uk, format="mixed")
            if parsed.notna().sum() >= 0.9 * len(vals):
                df[c] = parsed
                continue
        if not text.str.match(r"^0\d+$").any():
            num = pd.to_numeric(text.str.replace(r"[£$€,\s]", "", regex=True), errors="coerce")
            if num.notna().mean() > 0.95:
                df[c] = num.reindex(df.index)
                continue
        df[c] = s.map(lambda v: str(v).strip() if pd.notna(v) else None).astype("object")
    return df


def _excel(path: Path, rep: FileReport) -> None:
    for sheet, raw in pd.read_excel(path, sheet_name=None, header=None, dtype=object).items():
        df = _tidy(raw)
        if len(df) and df.shape[1] > 1:
            rep.tables.append(TableSource(path.name, str(sheet), df, "xlsx"))
    rep.note = f"{len(rep.tables)} table{'s' if len(rep.tables) != 1 else ''}"


def _csv(path: Path, rep: FileReport) -> None:
    text = path.read_bytes()
    try:
        head = text[:8192].decode("utf-8-sig")
        enc = "utf-8-sig"
    except UnicodeDecodeError:
        head, enc = text[:8192].decode("cp1252", "replace"), "cp1252"
    try:
        sep = csv.Sniffer().sniff(head, ",;\t|").delimiter
    except csv.Error:
        sep = ","
    df = _tidy(pd.read_csv(path, header=None, dtype=object, sep=sep, encoding=enc, keep_default_na=True))
    if len(df):
        rep.tables.append(TableSource(path.name, path.stem, df, "csv"))
    rep.note = f"{len(df):,} rows"


# ── Documents ────────────────────────────────────────────────────────────────

_STEP = re.compile(r"^\s*(?:step\s*)?(\d{1,2})[.):]\s+(?=\S)", re.I)


def _docx(path: Path, rep: FileReport) -> None:
    from docx import Document
    from docx.table import Table

    doc = Document(str(path))
    title, sections = path.stem, [Section("Opening", "")]
    for block in doc.iter_inner_content():
        if isinstance(block, Table):
            rows = [[c.text.strip() for c in r.cells] for r in block.rows]
            sections[-1].text += "".join("\n" + " | ".join(r) for r in rows)
            if len(rows) > 3 and len(rows[0]) > 1:
                df = _tidy(pd.DataFrame(rows, dtype=object))
                if len(df):
                    rep.tables.append(TableSource(path.name, f"{path.stem} table {len(rep.tables) + 1}", df, "docx-table"))
            continue
        text = block.text.strip()
        if not text:
            continue
        style = (block.style.name if block.style else "") or ""
        if style == "Title":
            title = text
        elif style.startswith("Heading"):
            sections.append(Section(text, ""))
        else:
            sections[-1].text += ("\n" if sections[-1].text else "") + text
            if style.startswith("List Number") or _STEP.match(text):
                sections[-1].steps.append(_STEP.sub("", text))
    sections = [s for s in sections if s.text or s.heading != "Opening"]
    rep.docs.append(DocSource(path.name, title, "docx", sections))
    rep.note = f"{len(sections)} sections"


def _pdf(path: Path, rep: FileReport) -> None:
    import pdfplumber

    lines: list[tuple[str, float, int]] = []
    with pdfplumber.open(path) as pdf:
        n = len(pdf.pages)
        blank = []
        for p, page in enumerate(pdf.pages, 1):
            got = page.extract_text_lines(return_chars=True)
            if not got and page.images:
                blank.append(p)
            for ln in got:
                lines.append((ln["text"].strip(), round(median(c["size"] for c in ln["chars"]), 1), p))
            for rows in page.extract_tables():
                if len(rows) >= 4 and len(rows[0]) >= 3:
                    df = _tidy(pd.DataFrame(rows, dtype=object))
                    if len(df):
                        rep.tables.append(TableSource(path.name, f"{path.stem} table {len(rep.tables) + 1}", df, "pdf-table"))
    if not lines:
        rep.status, rep.note = "needs_ocr", "This is a scan with no readable text. Run it through OCR and load it again."
        rep.docs.append(DocSource(path.name, path.stem, "pdf", [], n))
        return
    body = median(size for text, size, _ in lines for _ in range(max(1, len(text) // 20)))
    title, sections = path.stem, [Section("Opening", "", 1)]
    top = max(size for _, size, _ in lines)
    titled: list[str] = []
    for text, size, page in lines:
        if size == top and size > body * 1.3 and page == 1:
            titled.append(text)
        elif size > body * 1.12 and len(text) < 110:
            sections.append(Section(text, "", page))
        else:
            sec = sections[-1]
            sec.text += (" " if sec.text else "") + text
            if _STEP.match(text):
                sec.steps.append(_STEP.sub("", text))
    if titled:
        title = " ".join(titled)
    sections = [s for s in sections if s.text or s.heading != "Opening"]
    rep.docs.append(DocSource(path.name, title, "pdf", sections, n))
    rep.note = f"{n} page{'s' if n != 1 else ''}, {len(sections)} sections"
    if blank:
        rep.note += f". Page {', '.join(map(str, blank))} is a scan and was not read"
