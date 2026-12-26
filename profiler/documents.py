"""Read documents for what they are, who they involve, and the clauses that matter in a deal."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import lexicon as lx
from .ingest import DocSource, Section
from .tabular import Dataset


@dataclass
class Quote:
    file: str
    where: str
    text: str


@dataclass
class Clause:
    id: str
    name: str
    severity: str
    why: str
    ask: str
    file: str
    quotes: list[Quote]


@dataclass
class Party:
    key: str
    name: str
    mentions: int
    roles: dict[str, str] = field(default_factory=dict)       # file -> defined role
    files: list[str] = field(default_factory=list)
    match: dict | None = None                                 # record in a customer or supplier table
    is_target: bool = False


def classify(doc: DocSource) -> str:
    title = f"{doc.title} {doc.file}".lower()
    for name, pat in lx.DOC_TYPES:
        if re.search(pat, title):
            return name
    head = doc.text[:1500].lower()
    for name, pat in lx.DOC_TYPES[:-1]:
        if len(re.findall(pat, head)) >= 2:
            return name
    return "Document"


def where(sec: Section) -> str:
    return f"{sec.heading}, page {sec.page}" if sec.page else sec.heading


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])|\n", text) if s.strip()]


# ── Organisations ────────────────────────────────────────────────────────────

_ORG = re.compile(rf"((?:[A-Z][\w'’&]*|&)(?:[ -]+(?:[A-Z0-9][\w'’&]*|&)){{0,5}}?[ -]+{lx.LEGAL_FORMS})(?![\w])")
_ADVISER = re.compile(r"\s+(?:acts|is acting|advises)\b")
_DEFINED = re.compile(r"\s*\((?:the|“|\")\s*[\"“']?([A-Z][A-Za-z ]{2,24})[\"”']?\)")


def org_key(name: str) -> str:
    """'Mesa Steel Limited' and 'MESA STEEL LTD' are the same company."""
    s = re.sub(rf"\b{lx.LEGAL_FORMS}\b\.?", "", name)
    s = re.sub(r"[^a-z0-9& ]", " ", s.lower().replace("-", " "))
    return " ".join(w for w in s.split() if w not in ("the", "corp", "corporation", "co", "company", "group"))


def parties(docs: list[DocSource], sets: list[Dataset]) -> list[Party]:
    names: dict[str, Counter] = defaultdict(Counter)
    roles: dict[str, dict[str, str]] = defaultdict(dict)
    files: dict[str, set[str]] = defaultdict(set)
    for d in docs:
        for m in _ORG.finditer(d.text):
            key = org_key(m.group(1))
            if not key:
                continue
            names[key][" ".join(m.group(1).split())] += 1
            files[key].add(d.file)
            role = _DEFINED.match(d.text, m.end())
            if role:
                roles[key].setdefault(d.file, role.group(1).strip())
            elif _ADVISER.match(d.text, m.end()):
                roles[key].setdefault(d.file, "Adviser")
    book = register(sets)
    out = [Party(k, c.most_common(1)[0][0], sum(c.values()), roles[k], sorted(files[k]), book.get(k, [None])[0]) for k, c in names.items()]
    if out:
        target = max(out, key=lambda p: (len(p.files) + 2 * ("Company" in p.roles.values() or "Target" in p.roles.values()), p.mentions))
        target.is_target = True
        target.match = None
    return sorted(out, key=lambda p: (-p.is_target, -len(p.files), -p.mentions, p.name))


def register(sets: list[Dataset]) -> dict[str, list[dict]]:
    """Every company named in the customer and supplier tables, by normalised name."""
    out: dict[str, list[dict]] = defaultdict(list)
    for ds in sets:
        if ds.concept not in lx.PARTY_CONCEPTS or not ds.key:
            continue
        col = name_column(ds)
        if col:
            for k, n in zip(ds.frame[ds.key], ds.frame[col]):
                if isinstance(n, str) and org_key(n):
                    out[org_key(n)].append({"dataset": ds.id, "concept": ds.concept, "key": str(k), "name": n})
    return out


def name_column(ds: Dataset) -> str | None:
    return next((c.name for c in ds.columns if not c.personal and c.type == "text" and re.search(r"\bname\b", lx.words(c.name))), None)


# ── Clauses ──────────────────────────────────────────────────────────────────

def clauses(doc: DocSource, doc_type: str) -> list[Clause]:
    if doc_type in lx.OPERATING_DOCS:
        return []
    out = []
    for name, pat, sev, why, ask in lx.CLAUSES:
        quotes = []
        for sec in doc.sections:
            for s in sentences(sec.text):
                if re.search(pat, s, re.I):
                    quotes.append(Quote(doc.file, where(sec), s))
        if quotes:
            out.append(Clause(f"{lx.snake(doc.file.rsplit('.', 1)[0])}.{lx.snake(name)}", name, sev, why, ask, doc.file, quotes[:3]))
    return out


# ── Statements that data can test ────────────────────────────────────────────

_NUM = r"([\d][\d,]*(?:\.\d+)?)"
STATEMENTS = [
    ("top_customer", rf"no (?:single |one )?customer (?:accounts?|represents?|makes? up|contributes?)[^.]*?{_NUM}\s?(?:%|per ?cent)"),
    ("days_to_collect", rf"(?:invoices?|customers?|payments?)[^.]*?(?:collected|paid|settled|pay)[^.]*?{_NUM} days"),
    ("headcount", rf"employs? (?:about |approximately |around |over )?{_NUM}|(?:headcount|workforce) (?:of|is) {_NUM}"),
    ("revenue", rf"(?:revenues?|turnover|sales) (?:of|was|were) (?:about |approximately )?[£$€]\s?{_NUM}\s?(m|million|bn|k|thousand)?\b"),
    ("credit_check", r"(?:every|all) orders?[^.]*credit check"),
    ("approval_limit", rf"((?:purchase )?orders?|payments?|invoices?) (?:above|over|exceeding|greater than) [£$€]\s?{_NUM}[^.]*?approv"),
]


def statements(docs: list[DocSource], types: dict[str, str]) -> list[dict]:
    out: list[dict] = []
    for d in docs:
        if types.get(d.file) not in lx.CLAIM_DOCS | lx.OPERATING_DOCS:
            continue
        for sec in d.sections:
            for s in sentences(sec.text):
                for kind, pat in STATEMENTS:
                    m = re.search(pat, s, re.I)
                    if not m or (kind != "approval_limit" and types[d.file] in lx.OPERATING_DOCS):
                        continue
                    g = [x for x in m.groups() if x]
                    item = {"kind": kind, "quote": {"file": d.file, "where": where(sec), "text": s}, "subject": None, "value": None}
                    if kind == "approval_limit":
                        item["subject"], item["value"] = lx.singular(g[0].lower()), float(g[1].replace(",", ""))
                    elif g:
                        unit = {"m": 1e6, "million": 1e6, "bn": 1e9, "k": 1e3, "thousand": 1e3}.get(g[1].lower(), 1) if len(g) > 1 else 1
                        item["value"] = float(g[0].replace(",", "")) * unit
                    same = next((o for o in out if o["kind"] == kind and o["value"] == item["value"] and o["subject"] == item["subject"]), None)
                    if same:
                        same.setdefault("also", []).append(item["quote"])
                    else:
                        out.append(item)
    return out


def redact(text: str) -> str:
    """Remove email addresses and phone numbers from exported document text."""
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[email removed]", text)
    return re.sub(r"(?<![\w£$€,.])(?:\+\d{1,3}[\s-]?)?\(?0\d{2,4}\)?[\s-]\d{3,4}[\s-]?\d{3,4}\b", "[phone removed]", text)
