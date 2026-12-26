"""From profiled data to deal questions: identity, metrics, tested statements and findings."""

from __future__ import annotations

import re
from datetime import datetime

import pandas as pd

from . import lexicon as lx
from .documents import Clause, Party, register
from .ingest import DocSource, FileReport
from .process import Process
from .tabular import Dataset


def gbp(x: float) -> str:
    return f"£{x / 1e6:.2f}m" if abs(x) >= 1e6 else f"£{x / 1e3:.0f}k" if abs(x) >= 1e4 else f"£{x:,.0f}"


def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def table_sql(ds: Dataset) -> str:
    """The table KiroGraph creates for data/<dataset>.csv."""
    return f"data_rows_data_{ds.id}"


class Analysis:
    """Holds the profiled sources and derives everything the deal team reads."""

    def __init__(self, sets: list[Dataset], docs: list[DocSource], types: dict[str, str], people: list[Party],
                 clauses: list[Clause], processes: list[Process], said: list[dict], files: list[FileReport]):
        self.sets, self.docs, self.types, self.parties = sets, docs, types, people
        self.clauses, self.processes, self.said, self.files = clauses, processes, said, files
        self.by_id = {d.id: d for d in sets}
        self.metrics: list[dict] = []
        self.findings: list[dict] = []
        self.as_of = self._as_of()
        self.sales = self._flow("Customer", ("Invoice", "SalesOrder"))
        self.spend = self._flow("Supplier", ("PurchaseOrder", "Invoice"))
        self._measure()
        self.identity = self._identity()
        self.statements = [self._test(s) for s in said]
        self._find()

    # ── helpers ──────────────────────────────────────────────────────────────

    def _as_of(self) -> pd.Timestamp:
        """The date of the extract: the latest thing recorded as having happened."""
        seen = [p.log["at"].max() for p in self.processes]
        if not seen:
            seen = [d.frame[c].max() for d in self.sets for c in d.dates() if not re.search(lx.PLANNED, lx.words(c))]
        return max(seen).normalize() if seen else pd.Timestamp(datetime.now().date())

    def _of(self, concept: str) -> Dataset | None:
        return next((d for d in self.sets if d.concept == concept and d.key), None)

    def _flow(self, party: str, prefer: tuple[str, ...]) -> dict | None:
        """The table that shows money moving with a kind of party."""
        base = self._of(party)
        if not base:
            return None
        options = [(prefer.index(d.concept) if d.concept in prefer else 9, d) for d in self.sets
                   if d is not base and d.money() and d.link_to(base.id) and not d.is_log]
        if not options:
            return None
        ds = min(options, key=lambda o: o[0])[1]
        when = next((c for c in ds.dates() if not re.search(lx.PLANNED + "|paid|receiv|ship", lx.words(c))), None)
        df = ds.frame
        if when and df[when].notna().any() and (df[when].max() - df[when].min()).days > 370:
            df = df[df[when] > df[when].max() - pd.DateOffset(months=12)]
        link, money = ds.link_to(base.id), ds.money()
        by = df.groupby(link.column)[money].sum().sort_values(ascending=False)
        by = by[by.index.isin(set(base.frame[base.key]))]
        name = next((c.name for c in base.columns if re.search(r"\bname\b", lx.words(c.name)) and not c.personal), base.key)
        label = dict(zip(base.frame[base.key], base.frame[name]))
        return {"ds": ds, "base": base, "df": df, "money": money, "when": when, "column": link.column, "by": by,
                "total": float(df[money].sum()), "label": label, "name_col": name}

    def _metric(self, id: str, name: str, value: float, display: str, meaning: str, concept: str, ds: Dataset, sql: str | None) -> None:
        self.metrics.append({"id": id, "name": name, "value": round(float(value), 4), "display": display, "definition": meaning,
                             "concept": concept, "dataset": ds.id, "sql": sql})

    def m(self, id: str) -> float | None:
        return next((x["value"] for x in self.metrics if x["id"] == id), None)

    # ── metrics: the semantic layer ──────────────────────────────────────────

    def _measure(self) -> None:
        for flow, key, name, share in ((self.sales, "revenue", "Revenue", "top_customer_share"), (self.spend, "spend", "Supplier spend", "top_supplier_share")):
            if not flow:
                continue
            ds, t, money = flow["ds"], table_sql(flow["ds"]), ident(flow["money"])
            window = ""
            if len(flow["df"]) != len(ds.frame):
                window = f" WHERE {ident(flow['when'])} > '{(ds.frame[flow['when']].max() - pd.DateOffset(months=12)):%Y-%m-%d}'"
            self._metric(key, f"{name}, 12 months", flow["total"], gbp(flow["total"]), f"Sum of {flow['money']} in {ds.name}", ds.concept, ds,
                         f"SELECT SUM(CAST({money} AS REAL)) AS value FROM {t}{window}")
            if len(flow["by"]) and flow["total"]:
                top = flow["by"].index[0]
                who = flow["base"].concept.lower()
                self._metric(share, f"Largest {who}", flow["by"].iloc[0] / flow["total"], pct(flow["by"].iloc[0] / flow["total"]),
                             f"Share of {name.lower()} with {flow['label'].get(top, top)}", flow["base"].concept, ds,
                             f"SELECT MAX(s) / SUM(s) AS value FROM (SELECT SUM(CAST({money} AS REAL)) AS s FROM {t}{window} GROUP BY {ident(flow['column'])})")
        self.cash = self._cash()
        staff = self._of("Employee")
        if staff:
            self._metric("headcount", "Staff", len(staff.frame), str(len(staff.frame)), f"Rows in {staff.name}", "Employee", staff,
                         f"SELECT COUNT(*) AS value FROM {table_sql(staff)}")
        for p in self.processes:
            self.metrics.append({"id": f"{p.id}_days", "name": f"{p.name}, typical duration", "value": round(p.median_days, 2), "display": f"{p.median_days:.0f} days",
                                 "definition": f"Median days from first to last step over {plural(p.cases, 'case')}", "concept": None, "dataset": p.dataset, "sql": None})

    def _cash(self) -> dict | None:
        """How long invoices take to turn into cash, against the terms on the invoice."""
        for ds in self.sets:
            if ds.concept != "Invoice" or not ds.money():
                continue
            pick = lambda pat: next((c for c in ds.dates() if re.search(pat, lx.words(c))), None)
            paid, due = pick(r"paid|settled|received|payment"), pick(r"due")
            issued = next((c for c in ds.dates() if c not in (paid, due)), None)
            if not (paid and issued):
                continue
            df = ds.frame
            took = (df[paid] - df[issued]).dt.days.dropna()
            if took.empty:
                continue
            money, t = ds.money(), table_sql(ds)
            out = {"ds": ds, "paid": paid, "issued": issued, "due": due, "days": float(took.mean()), "open": float(df.loc[df[paid].isna(), money].sum())}
            jd = lambda c: f"julianday({ident(c)})"
            self._metric("days_to_collect", "Days to collect", out["days"], f"{out['days']:.0f} days", f"Average days from {issued} to {paid}, paid invoices only",
                         "Invoice", ds, f"SELECT AVG({jd(paid)} - {jd(issued)}) AS value FROM {t} WHERE {ident(paid)} IS NOT NULL AND {ident(paid)} <> ''")
            self._metric("receivables", "Unpaid invoices", out["open"], gbp(out["open"]), f"Sum of {money} where {paid} is empty", "Invoice", ds,
                         f"SELECT SUM(CAST({ident(money)} AS REAL)) AS value FROM {t} WHERE {ident(paid)} IS NULL OR {ident(paid)} = ''")
            if due:
                out["terms"] = float((df[due] - df[issued]).dt.days.mean())
                settled = df[df[paid].notna()]
                out["late"] = float((settled[paid] > settled[due]).mean())
                late_open = df[df[paid].isna() & (df[due] < self.as_of)]
                out["overdue"], out["overdue_n"] = float(late_open[money].sum()), len(late_open)
                if self.sales and out["days"] > out["terms"]:
                    out["trapped"] = (out["days"] - out["terms"]) * self.sales["total"] / 365
            return out
        return None

    # ── identity ─────────────────────────────────────────────────────────────

    def _identity(self) -> dict:
        target = next((p for p in self.parties if p.is_target), None)
        text = "\n".join(d.text for d in self.docs)
        facts: list[dict] = []

        def fact(label: str, value: str, source: str) -> None:
            facts.append({"label": label, "value": value, "source": source})

        for label, pat in (("Company number", r"(?:company|registered) (?:number|no\.?)[:\s]+([A-Z]{0,2}\d{6,8})"),
                           ("Registered office", r"registered office is (?:at )?([^.]{8,120})\."),
                           ("Incorporated", r"incorporated (?:in|on) ((?:\d{1,2} \w+ )?\d{4})")):
            for d in self.docs:
                m = re.search(pat, d.text, re.I)
                if m:
                    fact(label, m.group(1).strip(), d.file)
                    break
        for concept, label in (("Customer", "Customers"), ("Supplier", "Suppliers"), ("Product", "Products"), ("Employee", "Staff")):
            ds = self._of(concept)
            if ds:
                fact(label, f"{len(ds.frame):,}", ds.file)
        staff = self._of("Employee")
        site = next((c for d in ([staff] if staff else []) for c in d.columns if re.search(r"site|location|branch|office", lx.words(c.name))), None)
        if site:
            fact("Sites", ", ".join(sorted(map(str, staff.frame[site.name].dropna().unique()))), staff.file)

        corpus = " ".join([text.lower()] + [lx.words(c.name) + " " + " ".join(c.samples).lower() for d in self.sets for c in d.columns]
                          + [lx.words(a.name) for p in self.processes for a in p.activities])
        scored = []
        for sector, terms in lx.SECTORS.items():
            hits = {t: len(re.findall(rf"\b{re.escape(t)}", corpus)) for t in terms}
            hits = {t: n for t, n in hits.items() if n}
            scored.append({"sector": sector, "score": sum(1 + min(n, 9) / 3 for n in hits.values()) / len(terms) ** .5, "words": sorted(hits, key=lambda t: -hits[t])[:5]})
        scored.sort(key=lambda s: -s["score"])
        total = sum(s["score"] for s in scored) or 1
        for s in scored:
            s["share"] = s["score"] / total
        sure = scored[0]["score"] > 0 and scored[0]["score"] > 1.25 * scored[1]["score"]
        return {"name": target.name if target else None, "sector": scored[0]["sector"] if scored[0]["score"] else "Unknown",
                "sector_confidence": "inferred" if sure else "ambiguous", "sectors": scored[:4], "facts": facts, "as_of": f"{self.as_of:%Y-%m-%d}",
                "advisers": [{"name": p.name, "role": r} for p in self.parties for r in set(p.roles.values()) if r in ("Purchaser", "Buyer", "Adviser")]}

    # ── statements ───────────────────────────────────────────────────────────

    def _test(self, s: dict) -> dict:
        kind, v = s["kind"], s["value"]
        out = {**s, "verdict": "untested", "found": "Nothing in the files can test this.", "evidence": [], "nodes": []}

        def result(ok: bool, found: str, file: str, where: str, nodes: list[str]) -> dict:
            return {**out, "verdict": "supported" if ok else "contradicted", "found": found, "evidence": [{"file": file, "where": where, "text": found}], "nodes": nodes}

        if kind == "top_customer" and self.sales and self.m("top_customer_share") is not None:
            share, f = self.m("top_customer_share"), self.sales
            who = f["label"].get(f["by"].index[0], f["by"].index[0])
            return result(share <= v / 100, f"{who} accounts for {pct(share)} of revenue.", f["ds"].file, f["ds"].name, ["concept:Customer"])
        if kind == "days_to_collect" and self.cash:
            d = self.cash["days"]
            return result(d <= v * 1.05, f"Invoices take {d:.0f} days to collect on average.", self.cash["ds"].file, self.cash["ds"].name, ["concept:Invoice"])
        if kind == "headcount" and self.m("headcount"):
            n = self.m("headcount")
            ds = self._of("Employee")
            return result(abs(n - v) <= v * .03, f"The staff list has {n:.0f} people.", ds.file, ds.name, ["concept:Employee"])
        if kind == "revenue" and self.sales:
            t = self.sales["total"]
            return result(abs(t - v) <= v * .05, f"{self.sales['ds'].name} adds up to {gbp(t)} over 12 months.", self.sales["ds"].file, self.sales["ds"].name, [f"concept:{self.sales['ds'].concept}"])
        if kind == "credit_check":
            for p in self.processes:
                a = next((a for a in p.activities if "credit" in a.name.lower() and re.search("check", a.name, re.I)), None)
                ap = next((a for a in p.activities if re.search(lx.APPROVE, a.name.lower())), None)
                if a and ap:
                    approved, checked = (set(p.log[p.log.activity == x.name]["case"]) for x in (ap, a))
                    miss = approved - checked
                    return result(not miss, f"{plural(len(miss), 'order')} of {len(approved):,} were approved without one.", self.by_id[p.dataset].file, p.name, [f"activity:{p.id}.{lx.snake(a.name)}"])
        if kind == "approval_limit":
            r = self._limit(s["subject"], v)
            if r:
                p, a, over, miss, value = r
                out["miss"], out["value_missed"], out["examples"] = len(miss), value, sorted(miss)[:5]
                return result(not miss, f"{len(miss)} of {plural(len(over), 'case')} above {gbp(v)} went ahead with no approval, worth {gbp(value)}." if miss
                              else f"All {len(over)} cases above {gbp(v)} were approved.", self.by_id[p.dataset].file, p.name, [f"activity:{p.id}.{lx.snake(a)}"])
        return out

    def _limit(self, subject: str, limit: float):
        want = lx.stems(subject)
        for p in sorted(self.processes, key=lambda p: -len(want & set().union(*(lx.stems(a.name) for a in p.activities)))):
            ap = next((a.name for a in p.activities if re.search(lx.APPROVE, a.name.lower()) and want <= lx.stems(a.name)), None)
            if not ap or not p.case_link:
                continue
            ds = self.by_id[p.case_link[0]]
            if not ds.money():
                continue
            value = dict(zip(ds.frame[ds.key].astype(str), ds.frame[ds.money()]))
            pos = p.act(ap).position
            later = {a.name for a in p.activities if a.position > pos}
            went_on = set(p.log[p.log.activity.isin(later)]["case"])
            approved = set(p.log[p.log.activity == ap]["case"])
            over = {c for c in went_on | approved if value.get(c, 0) > limit}
            miss = over - approved
            return p, ap, over, miss, float(sum(value[c] for c in miss))
        return None

    # ── findings ─────────────────────────────────────────────────────────────

    def _add(self, severity: str, lens: str, title: str, detail: str, why: str, ask: str, evidence: list[dict], nodes: list[str], value: float | None = None) -> None:
        self.findings.append({"id": f"F{len(self.findings) + 1:02d}", "severity": severity, "lens": lens, "title": title, "detail": detail, "why": why,
                              "ask": ask, "evidence": evidence, "nodes": nodes, "value": value})

    def other_party(self, c: Clause) -> Party | None:
        """Who a clause is with: the other side of the contract, or a company the clause names."""
        others = [p for p in self.parties if not p.is_target]
        return next((p for p in others if c.file in p.roles), None) or next((p for p in others if any(p.name in q.text for q in c.quotes)), None)

    def _find(self) -> None:
        ev = lambda f, w, t: {"file": f, "where": w, "text": t}
        said = {s["kind"]: s for s in self.statements}
        contra = lambda k: [said[k]["quote"]] if k in said and said[k]["verdict"] == "contradicted" else []

        # Concentration
        for flow, concept, metric in ((self.sales, "Customer", "top_customer_share"), (self.spend, "Supplier", "top_supplier_share")):
            share = self.m(metric)
            if flow and share and share >= .2:
                top = flow["by"].index[0]
                who, amount = flow["label"].get(top, top), float(flow["by"].iloc[0])
                word = "revenue" if concept == "Customer" else "supplier spend"
                party = next((p for p in self.parties if p.match and p.match["key"] == str(top) and p.match["concept"] == concept), None)
                nodes = [f"concept:{concept}"] + ([f"party:{lx.snake(party.key)}"] if party else [])
                self._add("high" if share >= .3 else "medium", "Behaviour", f"{who} is {pct(share)} of {word}",
                          f"{gbp(amount)} of {gbp(flow['total'])} in 12 months. The next largest is {pct(flow['by'].iloc[1] / flow['total'])}." if len(flow["by"]) > 1 else f"{gbp(amount)} in 12 months.",
                          "Losing this customer would change what the business is worth." if concept == "Customer" else "The business depends on one source.",
                          "What is the relationship history, and what does the contract say about a sale?" if concept == "Customer" else "Is there a written contract, and who could replace this supplier?",
                          [ev(flow["ds"].file, flow["ds"].name, f"Sum of {flow['money']} by {flow['column']}")] + (contra("top_customer") if concept == "Customer" else []), nodes, amount)

        # Clauses that a sale would trigger or that the buyer would inherit
        for c in self.clauses:
            if c.severity not in ("high", "medium"):
                continue
            other = self.other_party(c)
            who = f": {other.name}" if other else ""
            extra = ""
            if other and other.match and self.sales and other.match["concept"] == "Customer" and other.match["key"] in self.sales["by"].index:
                extra = f" This party is {pct(self.sales['by'][other.match['key']] / self.sales['total'])} of revenue."
            self._add(c.severity, "Contracts", f"{c.name}{who}", c.quotes[0].text + extra, c.why, c.ask, [ev(q.file, q.where, q.text) for q in c.quotes],
                      [f"clause:{c.id}"] + ([f"party:{lx.snake(other.key)}"] if other else []))

        # Cash
        if self.cash and self.cash.get("terms") and self.cash["days"] > self.cash["terms"] * 1.15:
            c = self.cash
            trapped = c.get("trapped")
            self._add("medium", "Performance", f"Invoices take {c['days']:.0f} days to collect, not {c['terms']:.0f}",
                      f"{pct(c['late'])} of paid invoices were late. {plural(c['overdue_n'], 'unpaid invoice')} worth {gbp(c['overdue'])} were overdue on {self.as_of:%d %B %Y}.",
                      f"Collecting on time would release about {gbp(trapped)} of cash." if trapped else "Cash arrives later than the terms say.",
                      "Should the working capital target in the price reflect actual collection?",
                      [ev(c["ds"].file, c["ds"].name, f"{c['paid']} minus {c['issued']}")] + contra("days_to_collect"), ["concept:Invoice"], trapped)

        # Processes
        for p in self.processes:
            file = self.by_id[p.dataset].file
            slow = max(p.activities, key=lambda a: a.time_share)
            if slow.time_share >= .4 and len(p.activities) > 2:
                self._add("low", "Performance", f"{p.name}: {pct(slow.time_share)} of the time is spent waiting for \"{slow.name}\"",
                          f"The typical wait is {slow.wait_days:.0f} days out of {p.median_days:.0f}.", "This is the step to fix first after completion.", "What causes the wait?",
                          [ev(file, p.name, f"{p.events:,} events over {p.cases:,} cases")], [f"activity:{p.id}.{lx.snake(slow.name)}"])
            for k in p.checks:
                if k.activities and k.reached and k.skipped / k.reached >= .02:
                    step = f"activity:{p.id}.{lx.snake(k.activities[0])}"
                    if any(s["kind"] == "approval_limit" and s["verdict"] == "contradicted" and step in s["nodes"] for s in self.statements):
                        continue       # the approval limit finding covers it, with values
                    control = any(re.search(lx.APPROVE + r"|check|inspect|match", a.lower()) for a in k.activities)
                    self._add("medium" if control else "low", "Behaviour", f"{p.name}: \"{k.activities[0]}\" was skipped in {k.skipped:,} of {k.reached:,} cases",
                              f"The procedure says: {k.step}", "A written control is not being followed." if control else "Practice differs from the written procedure.",
                              "Who may skip this step, and is it recorded?", [ev(p.document, "Procedure", k.step), ev(file, p.name, "For example " + ", ".join(k.examples[:3]))]
                              + (contra("credit_check") if "credit" in k.activities[0].lower() else []), [f"activity:{p.id}.{lx.snake(k.activities[0])}"])
            if p.same_person:
                s = p.same_person
                self._add("high" if s["cases"] / s["of"] > .05 else "medium", "Behaviour", f"The same user created and approved {plural(s['cases'], 'case')}",
                          f"{p.name}: \"{s['create']}\" and \"{s['approve']}\" were done by one user in {pct(s['cases'] / s['of'])} of cases.",
                          "Nobody else checked these. That is how payment fraud goes unnoticed.", "Can the seller explain these cases? Review a sample of the largest.",
                          [ev(file, p.name, "For example " + ", ".join(s["examples"][:3]))], [f"activity:{p.id}.{lx.snake(s['approve'])}"])
            if p.rework_cases / p.cases >= .1:
                self._add("low", "Performance", f"{p.name}: {pct(p.rework_cases / p.cases)} of cases repeat a step", f"Repeated most: {', '.join(p.rework_steps[:3])}.",
                          "Repeated work costs time and hides errors.", "What sends work back?", [ev(file, p.name, f"{p.rework_cases:,} of {p.cases:,} cases")],
                          [f"activity:{p.id}.{lx.snake(p.rework_steps[0])}"])
            if not p.document:
                self._add("low", "Behaviour", f"{p.name} has no written procedure", f"The data shows {plural(p.cases, 'case')} but none of the documents describes the steps.",
                          "Knowledge of this process may sit with a few people.", "Is there a procedure that was not supplied?", [ev(file, p.name, p.source)], [f"process:{p.id}"])

        # Approval limits and other contradicted statements
        for s in self.statements:
            if s["verdict"] != "contradicted":
                continue
            if s["kind"] == "approval_limit":
                self._add("high", "Behaviour", f"{s['miss']} {s['subject']}s above {gbp(s['value'])} were never approved", s["found"], "A spending control is not working.",
                          "Were these approved some other way?", [s["quote"], *s.get("also", []), ev(s["evidence"][0]["file"], s["evidence"][0]["where"], "For example " + ", ".join(s["examples"][:3]))],
                          s["nodes"], s["value_missed"])
            if s["kind"] in ("headcount", "revenue"):
                self._add("medium", "Matching", "The memorandum and the data disagree on " + {"headcount": "staff numbers", "revenue": "revenue"}[s["kind"]],
                          f"{s['quote']['text']} {s['found']}", "One of the two is wrong or out of date.", "Can the seller reconcile the two figures?", [s["quote"], *s["evidence"]], s["nodes"])

        # Records
        for key, rows in register(self.sets).items():
            same = {}
            for r in rows:
                same.setdefault(r["dataset"], []).append(r)
            for ds_id, rs in same.items():
                if len({r["key"] for r in rs}) > 1:
                    ds = self.by_id[ds_id]
                    self._add("medium", "Matching", f"{rs[0]['name']} is recorded {len(rs)} times", f"{' and '.join(f'{r['key']} ({r['name']})' for r in rs)} look like one company.",
                              "Duplicate records hide total exposure and make double payment possible.", "Are these the same legal entity?",
                              [ev(ds.file, ds.name, ", ".join(r["key"] for r in rs))], [f"concept:{ds.concept}"])
        for d in self.sets:
            for k in d.links:
                if k.orphans and not d.is_log:
                    to = self.by_id[k.to_dataset]
                    lost = float(d.frame.loc[d.frame[k.column].notna() & ~d.frame[k.column].isin(to.frame[k.to_column]), d.money()].sum()) if d.money() else None
                    self._add("medium", "Data", f"{plural(k.orphans, 'row')} in {d.name.replace('_', ' ')} point at a {to.concept.lower()} that does not exist",
                              f"{k.column} has values that are not in {to.name.replace('_', ' ')}." + (f" They are worth {gbp(lost)}." if lost else ""),
                              "Those amounts cannot be tied to a real counterparty.", "What are these records?", [ev(d.file, d.name, k.column)], [f"dataset:{d.id}"], lost)
        for f in self.files:
            if f.status != "read":
                self._add("medium" if f.status == "needs_ocr" else "low", "Data", f"{f.file} could not be read", f.note, "It may contain terms nobody has reviewed.",
                          "Can the seller supply a text version?", [ev(f.file, "Whole file", f.note)], [f"document:{lx.snake(f.file)}"] if f.docs else [])
        personal = [(d, [c.name for c in d.columns if c.personal]) for d in self.sets if any(c.personal for c in d.columns)]
        if personal:
            self._add("low", "Data", f"Personal data in {plural(len(personal), 'table')}", "; ".join(f"{d.name}: {', '.join(cs)}" for d, cs in personal),
                      "It must be handled under data protection law. The profiler masks it on export.", "Did the seller have a lawful basis to share it at this stage?",
                      [ev(d.file, d.name, ", ".join(cs)) for d, cs in personal], [f"dataset:{d.id}" for d, _ in personal])
        order = {"high": 0, "medium": 1, "low": 2}
        self.findings.sort(key=lambda f: (order[f["severity"]], -(f["value"] or 0)))
        for i, f in enumerate(self.findings, 1):
            f["id"] = f"F{i:02d}"

    # ── what each table is worth ─────────────────────────────────────────────

    def data_value(self) -> list[dict]:
        """How ready each table is to be used: complete, identified and joined. Equal weights, no secrets."""
        inbound: dict[str, int] = {}
        for d in self.sets:
            for k in d.links:
                inbound[k.to_dataset] = inbound.get(k.to_dataset, 0) + 1
        out = []
        for d in self.sets:
            used = [p.name for p in self.processes if p.dataset == d.id or (p.case_link and p.case_link[0] == d.id)]
            clean = 1 - min(1, sum(k.orphans for k in d.links) / max(1, len(d.frame)))
            identified = 1.0 if d.key or d.is_log else 0.0
            joined = 1.0 if d.links or inbound.get(d.id) else 0.0
            money = d.money()
            out.append({"dataset": d.id, "ready": round((d.completeness + clean + identified + joined) / 4, 3), "complete": round(d.completeness, 3),
                        "clean_links": round(clean, 3), "identified": bool(identified), "joined": bool(joined), "links": len(d.links) + inbound.get(d.id, 0),
                        "processes": used, "metrics": [m["name"] for m in self.metrics if m["dataset"] == d.id or (m["concept"] and m["concept"] == d.concept and d.key)],
                        "money": float(d.frame[money].sum()) if money and not d.is_log and d.origin in ("xlsx", "csv") else None})
        return sorted(out, key=lambda x: (-x["ready"], -(x["money"] or 0)))
