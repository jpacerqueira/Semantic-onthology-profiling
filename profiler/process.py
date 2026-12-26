"""Process profiling, borrowed from software profiling: which step does the time go to?

A process comes from an event log (case, activity, time) or, when there is none, from a table
whose date columns are the milestones of each row.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import pandas as pd

from . import lexicon as lx
from .ingest import DocSource
from .tabular import Dataset


@dataclass
class Activity:
    name: str
    cases: int
    events: int
    roles: list[str]
    wait_days: float          # median days waited for this step
    time_share: float         # share of all elapsed time spent waiting for it
    position: float           # mean relative position in a case, 0..1
    documented: bool | None = None


@dataclass
class Flow:
    source: str
    target: str
    count: int
    wait_days: float


@dataclass
class Check:
    step: str                 # as written in the procedure
    activities: list[str]
    skipped: int              # cases that went on without it
    reached: int              # cases where it should have happened
    examples: list[str] = field(default_factory=list)


@dataclass
class Process:
    id: str
    name: str
    purpose: str
    dataset: str
    source: str               # "event log" | "milestone dates"
    cases: int
    events: int
    first: str
    last: str
    median_days: float
    p90_days: float
    activities: list[Activity]
    flows: list[Flow]
    variants: list[dict]
    variant_count: int
    rework_cases: int
    rework_steps: list[str]
    case_link: tuple[str, str] | None = None        # dataset, key that a case identifies
    same_person: dict | None = None
    document: str | None = None
    checks: list[Check] = field(default_factory=list)
    undocumented: list[str] = field(default_factory=list)
    log: pd.DataFrame | None = None                 # case, activity, at, role, user

    def act(self, name: str) -> Activity:
        return next(a for a in self.activities if a.name == name)


def discover(sets: list[Dataset], docs: list[DocSource], doc_types: dict[str, str]) -> list[Process]:
    found: list[Process] = []
    for ds in sets:
        log, how = _event_log(ds), "event log"
        if log is None and ds.origin in ("xlsx", "csv"):
            log, how = _milestones(ds), "milestone dates"
        if log is None or log["case"].nunique() < 5:
            continue
        if how == "event log":
            ds.is_log, ds.concept, ds.key = True, None, None
        found.append(_measure(ds, log, how, {p.id for p in found}))
    for d in docs:
        if doc_types.get(d.file) in lx.OPERATING_DOCS:
            for sec in d.sections:
                if len(sec.steps) >= 3:
                    _conform(found, d, sec.steps)
    return found


# ── Finding the log ──────────────────────────────────────────────────────────

def _pick(ds: Dataset, pattern: str, types: tuple[str, ...]) -> str | None:
    return next((c.name for c in ds.columns if c.type in types and re.search(pattern, lx.snake(c.name))), None)


def _event_log(ds: Dataset) -> pd.DataFrame | None:
    at = _pick(ds, lx.STAMP, ("date",))
    case = _pick(ds, lx.CASE, ("text", "integer"))
    if not at or not case:
        return None
    df = ds.frame
    if len(df) / max(1, df[case].nunique()) < 1.5:
        return None                      # one row per case: a table, not a log
    act = _pick(ds, lx.ACTIVITY, ("text",))
    if not act:
        for c in ds.columns:
            if c.type == "text" and c.name != case and 3 <= c.distinct <= 40 and not c.personal \
                    and not re.search(lx.ROLE, lx.snake(c.name)) and df.groupby(case)[c.name].nunique().mean() > 1.5:
                act = c.name
                break
    if not act:
        return None
    role, user = _pick(ds, lx.ROLE, ("text",)), _pick(ds, lx.ACTOR, ("text", "integer"))
    log = pd.DataFrame({"case": df[case].astype(str), "activity": df[act].astype(str).str.strip(), "at": df[at],
                        "role": df[role] if role else None, "user": df[user] if user else None})
    return log.dropna(subset=["case", "activity", "at"]).sort_values(["case", "at"], kind="stable").reset_index(drop=True)


def _milestones(ds: Dataset) -> pd.DataFrame | None:
    """A claims register with opened, inspected and decided dates is a process nobody logged."""
    if not ds.key:
        return None
    cols = [c for c in ds.dates() if not re.search(lx.PLANNED, lx.words(c))]
    if len(cols) < 3:
        return None
    df = ds.frame
    base = df[cols].min(axis=1)
    cols.sort(key=lambda c: (df[c] - base).median())
    pairs = [(df[a] <= df[b])[df[a].notna() & df[b].notna()].mean() for a, b in zip(cols, cols[1:])]
    if any(p < 0.7 for p in pairs if pd.notna(p)):
        return None
    noun = re.sub(r"(?<!^)([A-Z])", r" \1", ds.concept or "").strip()
    rows = []
    for c in cols:
        verb = re.sub(r"\b(date|time|on|at)\b", "", lx.words(c)).strip().title()
        label = verb if lx.stems(noun) & lx.stems(verb) else f"{noun} {verb}"
        rows.append(pd.DataFrame({"case": df[ds.key].astype(str), "activity": label, "at": df[c], "role": None, "user": None}))
    log = pd.concat(rows, ignore_index=True).dropna(subset=["at"])
    return log.sort_values(["case", "at"], kind="stable").reset_index(drop=True)


def _name(ds: Dataset, acts: list[str]) -> tuple[str, str]:
    text = " ".join(lx.words(a) for a in acts)
    title = lx.words(ds.name)
    best = (0.0, "", "")
    for name, (signals, purpose) in lx.PROCESSES.items():
        score = sum(bool(re.search(rf"\b{re.escape(s)}", text)) for s in signals) / len(signals)
        if lx.words(name) in title:
            score += 1
        best = max(best, (score, name, purpose))
    if best[0] >= 0.3:
        return best[1], best[2]
    clean = re.sub(r"\b(events?|log|data|extract|history|register)\b", "", title).strip() or title
    return clean.title(), "Found in the data. No standard process matches it closely"


# ── Measuring it ─────────────────────────────────────────────────────────────

def _measure(ds: Dataset, log: pd.DataFrame, how: str, taken: set[str]) -> Process:
    g = log.groupby("case", sort=False)
    log["next"] = g["activity"].shift(-1)
    log["wait"] = (log["at"] - g["at"].shift(1)).dt.total_seconds() / 86400
    size = g["activity"].transform("size")
    log["pos"] = g.cumcount() / (size - 1).clip(lower=1)
    spans = (g["at"].max() - g["at"].min()).dt.total_seconds() / 86400
    total = max(log["wait"].sum(), 1e-9)

    acts = []
    for name, part in log.groupby("activity", sort=False):
        w = part["wait"].dropna()
        acts.append(Activity(name, part["case"].nunique(), len(part), sorted(part["role"].dropna().astype(str).unique()),
                             float(w.median()) if len(w) else 0.0, float(w.sum() / total), float(part["pos"].mean())))
    acts.sort(key=lambda a: a.position)

    nxt = log.assign(next_wait=g["wait"].shift(-1)).dropna(subset=["next"])
    flows = [Flow(a, b, len(p), float(p["next_wait"].median())) for (a, b), p in nxt.groupby(["activity", "next"], sort=False)]
    flows.sort(key=lambda f: -f.count)

    paths = g["activity"].agg(tuple)
    counts = Counter(paths)
    variants = [{"path": list(p), "cases": n, "share": n / len(paths), "median_days": float(spans[paths[paths == p].index].median())}
                for p, n in counts.most_common(8)]
    repeats = log.groupby(["case", "activity"]).size()
    repeats = repeats[repeats > 1]
    name, purpose = _name(ds, [a.name for a in acts])
    pid = lx.snake(name)
    if pid in taken:
        name = f"{name} ({ds.name})"
        pid = lx.snake(name)
    link = None
    for k in ds.links:
        if ds.frame[k.column].astype(str).isin(log["case"]).all():
            link = (k.to_dataset, k.to_column)
            break
    if how == "milestone dates":
        link = (ds.id, ds.key)
    return Process(pid, name, purpose, ds.id, how, log["case"].nunique(), len(log), f"{log['at'].min():%Y-%m-%d}", f"{log['at'].max():%Y-%m-%d}",
                   float(spans.median()), float(spans.quantile(.9)), acts, flows, variants, len(counts),
                   repeats.index.get_level_values(0).nunique(), [a for a, _ in Counter(repeats.index.get_level_values(1)).most_common()],
                   link, _same_person(log), log=log[["case", "activity", "at", "role", "user"]])


def _same_person(log: pd.DataFrame) -> dict | None:
    """Did one person both create and approve the same thing? Reports counts, never who."""
    if log["user"].isna().all():
        return None
    names = log["activity"].unique()
    for ap in (a for a in names if re.search(lx.APPROVE, a.lower())):
        for cr in (a for a in names if re.search(lx.CREATE, a.lower())):
            verb = {lx.stem(lx.words(ap).split()[0]), lx.stem(lx.words(cr).split()[0])}
            if not (lx.stems(ap) - verb) & (lx.stems(cr) - verb):
                continue
            both = log[log.activity == cr].merge(log[log.activity == ap], on="case")
            hit = both[both.user_x.notna() & (both.user_x == both.user_y)]["case"].unique()
            if len(hit):
                return {"create": cr, "approve": ap, "cases": len(hit), "of": both["case"].nunique(), "examples": sorted(hit)[:5]}
    return None


# ── Comparing it with the written procedure ──────────────────────────────────

def _match(steps: list[str], acts: list[str]) -> list[list[str]]:
    """For each written step, the logged activities it describes. The verb must be the step's own."""
    verbs = {lx.stem(lx.words(a).split()[0]) for a in acts}
    out: list[list[str]] = []
    taken: set[str] = set()
    for step in steps:
        got: list[str] = []
        for clause in re.split(r",\s*(?:or|and)\s+|;|\.\s+", step):
            toks = [lx.stem(w) for w in lx.words(clause).split()]
            main = next((t for t in toks if t in verbs), None)
            for a in acts:
                need = lx.stems(a)
                if main and a not in taken and lx.stem(lx.words(a).split()[0]) == main and len(need & set(toks)) / len(need) >= 0.66:
                    got.append(a)
                    taken.add(a)
        out.append(got)
    return out


def _conform(found: list[Process], doc: DocSource, steps: list[str]) -> None:
    best, best_match = None, []
    for p in found:
        if p.document:
            continue
        m = _match(steps, [a.name for a in p.activities])
        if sum(bool(x) for x in m) > sum(bool(x) for x in best_match):
            best, best_match = p, m
    if best is None or sum(bool(x) for x in best_match) < max(2, len(steps) * 0.5):
        return
    best.document = doc.file
    log = best.log
    seen: dict[str, set[str]] = defaultdict(set)
    for a, part in log.groupby("activity"):
        seen[a] = set(part["case"])
    for i, (step, acts) in enumerate(zip(steps, best_match)):
        later = set().union(*(seen[a] for m in best_match[i + 1:] for a in m)) if i + 1 < len(steps) else set()
        done = set().union(*(seen[a] for a in acts)) if acts else set()
        skipped = later - done if acts else set()
        best.checks.append(Check(step, acts, len(skipped), len(later | done), sorted(skipped)[:5]))
    covered = {a for m in best_match for a in m}
    for a in best.activities:
        a.documented = a.name in covered
    best.undocumented = [a.name for a in best.activities if not a.documented]
