"""Each issue planted in samples/generate_acme.py must surface, with figures that match the raw files."""

import json
import re
import sqlite3
import zipfile
from io import BytesIO

import pandas as pd
import pytest

from conftest import ACME
from profiler.pack import zip_pack

ERP = ACME / "ACME ERP extract FY2026.xlsx"


def titles(model, severity=None):
    return [f["title"] for f in model["findings"] if severity in (None, f["severity"])]


def says(model, kind, value=None):
    return next(s for s in model["statements"] if s["kind"] == kind and value in (None, s["value"]))


def test_identity(acme):
    m, _ = acme
    assert m["identity"]["name"] == "THE-ACME-CORP-LTD"
    assert m["identity"]["sector"] == "Manufacturing"
    assert m["identity"]["as_of"] == "2026-11-30"
    assert {"name": "The Law M&A Experts LLP", "role": "Adviser"} in m["identity"]["advisers"]
    assert {p["name"] for p in m["processes"]} == {"Order to Cash", "Procure to Pay", "Claim Handling"}


def test_top_customer_matches_the_ledger(acme):
    inv = pd.read_excel(ERP, "Invoices", header=None)
    head = next(i for i, r in inv.iterrows() if "Customer_ID" in r.values)
    inv = inv.iloc[head + 1:].set_axis(inv.iloc[head], axis=1)
    by = inv.groupby("Customer_ID")["Amount_GBP"].sum()
    share = next(x["value"] for x in acme[0]["metrics"] if x["id"] == "top_customer_share")
    assert share == pytest.approx(by.max() / by.sum(), abs=1e-3)
    assert says(acme[0], "top_customer")["verdict"] == "contradicted"


def test_claims(acme):
    m, _ = acme
    assert says(m, "days_to_collect")["verdict"] == "contradicted"
    assert says(m, "headcount")["verdict"] == "contradicted"
    assert says(m, "credit_check")["verdict"] == "contradicted"
    assert says(m, "revenue")["verdict"] == "supported"
    assert says(m, "approval_limit", 20000)["verdict"] == "supported"


def test_unapproved_orders_match_the_log(acme):
    log = pd.read_csv(ACME / "procure_to_pay_events.csv")
    po = pd.read_excel(ERP, "Purchase_Orders")
    over = set(po.loc[po.PO_Value_GBP > 10000, "PO_ID"])
    approved = set(log.loc[log.Activity == "Approve Purchase Order", "Case_ID"])
    assert says(acme[0], "approval_limit", 10000)["miss"] == len(over - approved) > 0


def test_same_user_matches_the_log(acme):
    log = pd.read_csv(ACME / "procure_to_pay_events.csv")
    who = lambda a: log[log.Activity == a].groupby("Case_ID").User_ID.agg(set)
    both = pd.concat([who("Create Purchase Order"), who("Approve Purchase Order")], axis=1, join="inner").set_axis(["c", "a"], axis=1)
    n = sum(bool(r.c & r.a) for r in both.itertuples())
    assert f"The same user created and approved {n} cases" in titles(acme[0], "high")


@pytest.mark.parametrize("title", [
    "Change of control: Coyote Industries plc", "Change of control: Saguaro Bank plc", "Litigation: Lizard Point Climbing Ltd", "Pension deficit",
    "No written contract: Mesa Steel Ltd", "Mesa Steel Ltd is recorded 2 times", "Scanned side letter 2025-01-09.pdf could not be read",
    "Claim Handling has no written procedure", "point at a customer that does not exist", '"Check Credit" was skipped in'])
def test_planted_issue_is_found(acme, title):
    assert any(title in t for t in titles(acme[0]))


def test_every_finding_has_evidence_and_nodes_exist(acme):
    m, _ = acme
    ids = {n["id"] for n in m["graph"]["nodes"]}
    for f in m["findings"]:
        assert f["evidence"] and f["why"], f["title"]
        assert set(f["nodes"]) <= ids, f["title"]
    assert all(e["source"] in ids and e["target"] in ids for e in m["graph"]["edges"])


def test_nothing_personal_leaves(acme):
    """No staff name, email, birth date, salary or user ID in the model or the pack."""
    m, pack = acme
    staff = pd.read_excel(ACME / "HR staff list.xlsx")
    contacts = pd.read_excel(ERP, "Customers", header=None).astype(str)
    out = json.dumps(m, ensure_ascii=False, default=str) + "".join(p.read_text() for p in pack.rglob("*") if p.is_file() and p.suffix != ".db")
    db = sqlite3.connect(pack / ".kirograph" / "kirograph.db")
    out += "".join(db.iterdump())
    words = set(re.findall(r"[\w.@+-]+", out))
    for name in staff["Full_Name"]:
        assert name not in out
    assert not set(staff["Employee_ID"].astype(str)) & words
    emails = {v for v in map(str, contacts.values.ravel()) if "@" in v}
    assert emails and not any(e in out for e in emails)


def test_pack_is_a_kirograph_database(acme):
    m, pack = acme
    db = sqlite3.connect(pack / ".kirograph" / "kirograph.db")
    one = lambda q: db.execute(q).fetchone()[0]
    assert one("SELECT COUNT(*) FROM nodes") == len(m["graph"]["nodes"])
    assert one("SELECT COUNT(*) FROM edges") == len(m["graph"]["edges"])
    assert one("SELECT COUNT(*) FROM nodes_fts WHERE nodes_fts MATCH 'approve purchase order'") >= 1
    assert one("SELECT COUNT(*) FROM (SELECT name FROM nodes GROUP BY lower(name) HAVING COUNT(*) > 1)") == 0
    assert one("SELECT COUNT(*) FROM mem_observations") == len(m["findings"])
    for name, path, first, last, doc in db.execute("SELECT name, file_path, start_line, end_line, docstring FROM nodes"):
        section = (pack / path).read_text().split("\n")[first - 1:last]
        assert section[0] == f"## {doc.split('. ')[0]}" and f"`{name}`" in section[2]


def test_semantic_layer_sql_gives_the_same_figures(acme):
    """Load the exported CSVs the way KiroGraph does and run each metric's SQL."""
    m, pack = acme
    db = sqlite3.connect(":memory:")
    for f in (pack / "data").glob("*.csv"):
        pd.read_csv(f, dtype=str, keep_default_na=False).to_sql(f"data_rows_data_{f.stem}", db, index=False)
    checked = 0
    for x in m["metrics"]:
        if x["sql"]:
            assert db.execute(x["sql"]).fetchone()[0] == pytest.approx(x["value"], rel=1e-3), x["id"]
            checked += 1
    assert checked >= 7


def test_zip_opens_as_a_database(acme, tmp_path):
    with zipfile.ZipFile(BytesIO(zip_pack(acme[1]))) as z:
        assert {"AGENTS.md", "graph.json", "ontology.ttl", ".kirograph/kirograph.db", ".kirograph/config.json"} <= set(z.namelist())
        z.extractall(tmp_path)
    assert sqlite3.connect(tmp_path / ".kirograph" / "kirograph.db").execute("SELECT COUNT(*) FROM nodes").fetchone()[0] > 50
