"""Data profiling: what each table is about, which column identifies it, and how tables join."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

import pandas as pd

from . import lexicon as lx
from .ingest import TableSource


@dataclass
class Column:
    name: str
    type: str                 # text | integer | decimal | date | boolean
    meaning: str              # identifier | reference | money | quantity | date | category | text | personal
    null_pct: float
    distinct: int
    unique: bool
    personal: bool
    minimum: str | None = None
    maximum: str | None = None
    mean: float | None = None
    samples: list[str] = field(default_factory=list)


@dataclass
class Link:
    column: str
    to_dataset: str
    to_column: str
    coverage: float           # share of distinct values found on the other side
    orphans: int              # rows that point at nothing
    confidence: str           # extracted | inferred | ambiguous


@dataclass
class Dataset:
    id: str
    name: str
    file: str
    origin: str
    frame: pd.DataFrame
    columns: list[Column]
    concept: str | None = None
    key: str | None = None
    links: list[Link] = field(default_factory=list)
    is_log: bool = False
    completeness: float = 1.0

    def col(self, name: str) -> Column:
        return next(c for c in self.columns if c.name == name)

    def money(self) -> str | None:
        """The column that carries this table's value, if it has one."""
        hits = [c for c in self.columns if c.meaning == "money" and not c.personal]
        best = [c for c in hits if not re.search(lx.NOT_REVENUE, lx.words(c.name))]
        return (best or [None])[0].name if best else None

    def dates(self) -> list[str]:
        return [c.name for c in self.columns if c.type == "date" and not c.personal]

    def link_to(self, dataset_id: str) -> Link | None:
        return next((k for k in self.links if k.to_dataset == dataset_id), None)


def profile(tables: list[TableSource]) -> list[Dataset]:
    out: list[Dataset] = []
    used: set[str] = set()
    for t in tables:
        name = t.name
        if re.fullmatch(r"(sheet|table|data|export|extract)[\s_]*\d*", name, re.I):
            name = t.file.rsplit(".", 1)[0]
        base = lx.snake(name)
        ds_id, n = base, 2
        while ds_id in used:
            ds_id, n = f"{base}_{n}", n + 1
        used.add(ds_id)
        ds = Dataset(ds_id, name, t.file, t.origin, t.frame, [_column(t.frame, c) for c in t.frame.columns])
        ds.completeness = 1 - float(t.frame.isna().to_numpy().mean())
        if t.origin in ("xlsx", "csv"):
            ds.concept = _concept(ds)
            ds.key = _key(ds)
        _people(ds)
        out.append(ds)
    _join(out)
    return out


def _column(df: pd.DataFrame, name: str) -> Column:
    s = df[name]
    v = s.dropna()
    w = lx.words(name)
    is_date = pd.api.types.is_datetime64_any_dtype(s)
    is_num = pd.api.types.is_numeric_dtype(s)
    kind = "date" if is_date else "text"
    if is_num:
        kind = "integer" if len(v) and (v % 1 == 0).all() else "decimal"
    distinct = int(v.nunique())
    personal = bool(re.search(lx.PERSONAL, lx.snake(name)))
    if personal:
        meaning = "personal"
    elif re.search(r"\b(id|sku|code|ref|reference|number|no)$", w):
        meaning = "identifier"
    elif is_date:
        meaning = "date"
    elif is_num and re.search(lx.MONEY, w) and not re.search(r"days|terms|pct|percent|rate", w):
        meaning = "money"
    elif is_num:
        meaning = "quantity"
    elif len(v) and distinct <= 25 and distinct / len(v) < 0.5:
        meaning = "category"
    else:
        meaning = "text"
    c = Column(name, kind, meaning, float(s.isna().mean()), distinct, bool(len(v)) and distinct == len(s), personal)
    if len(v) and not personal:
        fmt = (lambda x: x.strftime("%Y-%m-%d")) if is_date else (lambda x: f"{x:g}" if is_num and abs(x) < 1e6 else str(x))
        if is_date or is_num:
            c.minimum, c.maximum = fmt(v.min()), fmt(v.max())
        if is_num:
            c.mean = float(v.mean())
        c.samples = [fmt(x) for x in v.drop_duplicates().head(4)]
    return c


def _concept(ds: Dataset) -> str:
    """Name the business concept a table describes, from its title and then its key column."""
    def lookup(text: str) -> str | None:
        toks = " " + " ".join(lx.singular(w) for w in lx.words(text).split()) + " "
        hits = [(len(syn), c) for c, (syns, _) in lx.CONCEPTS.items() for syn in syns if f" {syn} " in toks]
        return max(hits)[1] if hits else None

    found = lookup(ds.name)
    if not found:
        first = lx.words(ds.columns[0].name)
        if ds.columns[0].meaning == "identifier" and ds.columns[0].unique:
            found = lookup(re.sub(r"\b(id|no|number|ref|code)$", "", first))
    return found or lx.camel(" ".join(lx.singular(w) for w in lx.words(ds.name).split()))


def _key(ds: Dataset) -> str | None:
    want = lx.stems(re.sub(r"([a-z])([A-Z])", r"\1 \2", ds.concept or ""))
    best = None
    for i, c in enumerate(ds.columns):
        if not c.unique or c.type in ("date", "decimal") or c.personal:
            continue
        score = (2 if c.meaning == "identifier" else 0) + (1 if want & lx.stems(c.name) else 0) + (1 if i == 0 else 0)
        if score >= 2 and (best is None or score > best[0]):
            best = (score, c.name)
    return best[1] if best else None


def _people(ds: Dataset) -> None:
    """In a table about people, any name column is personal data."""
    if ds.concept in lx.PEOPLE_CONCEPTS:
        for c in ds.columns:
            if re.search(r"\bname\b", lx.words(c.name)):
                c.personal, c.meaning = True, "personal"
    for c in ds.columns:
        if c.personal:
            c.minimum = c.maximum = c.mean = None
            c.samples = []


def _join(sets: list[Dataset]) -> None:
    keys = [(d, d.key, set(d.frame[d.key].dropna())) for d in sets if d.key]
    for a in sets:
        for c in a.columns:
            if c.name == a.key or c.type in ("date", "decimal") or c.personal or c.distinct < 1:
                continue
            vals = a.frame[c.name].dropna()
            distinct = set(vals)
            best: tuple[float, Link] | None = None
            for b, bk, bset in keys:
                if b is a:
                    continue
                inside = len(distinct & bset) / len(distinct)
                named = lx.snake(c.name) == lx.snake(bk) or bool(lx.stems(c.name) & lx.stems(b.name) - {"id"})
                if inside < 0.8 or (c.type == "integer" and not named) or (len(distinct) < 3 and not named):
                    continue
                conf = "extracted" if lx.snake(c.name) == lx.snake(bk) else "inferred" if inside > 0.95 else "ambiguous"
                link = Link(c.name, b.id, bk, inside, int((~vals.isin(bset)).sum()), conf)
                rank = inside + (0.5 if named else 0)
                if best is None or rank > best[0]:
                    best = (rank, link)
            if best:
                a.links.append(best[1])
                if c.meaning in ("identifier", "text", "category", "quantity"):
                    c.meaning = "reference"


def mask(value, salt: str) -> str | None:
    """Replace a personal value with a stable token, so rows still join but nobody is named."""
    if pd.isna(value):
        return None
    return "person-" + hashlib.sha256(f"{salt}|{value}".encode()).hexdigest()[:8]


def masked_frame(ds: Dataset, salt: str, people_keys: set[tuple[str, str]]) -> pd.DataFrame:
    df = ds.frame.copy()
    for c in ds.columns:
        if c.personal:
            df[c.name] = df[c.name].map(lambda v: mask(v, salt)) if c.type == "text" else None
        elif (ds.id, c.name) in people_keys:
            df[c.name] = df[c.name].map(lambda v: mask(v, salt))
    return df


def people_keys(sets: list[Dataset]) -> set[tuple[str, str]]:
    """Columns holding staff identifiers: the staff table's key and everything that points at it."""
    staff = {d.id for d in sets if d.concept in lx.PEOPLE_CONCEPTS}
    out = {(d.id, d.key) for d in sets if d.id in staff and d.key}
    out |= {(d.id, k.column) for d in sets for k in d.links if k.to_dataset in staff}
    out |= {(d.id, c.name) for d in sets if d.is_log for c in d.columns if re.search(lx.ACTOR, lx.snake(c.name))}
    return out


def contract(ds: Dataset, by_id: dict[str, Dataset]) -> dict:
    """The data contract implied by the data: what a consumer may rely on, and what is broken today."""
    cols, broken = [], []
    for c in ds.columns:
        rule: dict = {"name": c.name, "type": c.type, "meaning": c.meaning}
        if c.null_pct == 0:
            rule["required"] = True
        if c.unique and c.name == ds.key:
            rule["unique"] = True
        if c.meaning == "category":
            rule["allowed"] = sorted(map(str, ds.frame[c.name].dropna().unique()))
        if c.personal:
            rule["personal_data"] = True
        link = next((k for k in ds.links if k.column == c.name), None)
        if link:
            rule["references"] = f"{link.to_dataset}.{link.to_column}"
            if link.orphans:
                broken.append(f"{link.orphans} rows have a {c.name} that is not in {by_id[link.to_dataset].name}")
        if c.meaning == "money" and c.minimum is not None and float(ds.frame[c.name].min()) >= 0:
            rule["minimum"] = 0
        cols.append(rule)
    if not ds.key and ds.concept and not ds.is_log:
        broken.append("No column identifies each row")
    return {"dataset": ds.id, "source": ds.file, "concept": ds.concept, "key": ds.key, "rows": len(ds.frame), "columns": cols, "broken": broken}
