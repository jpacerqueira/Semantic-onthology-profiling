"""The engine on another business, on bad input, and the rules for uploads."""

import pytest

from profiler import pipeline, store
from profiler.documents import org_key, redact
from profiler.ui.kiro import vocabulary


def test_another_business(clinic):
    m, pack = clinic
    assert m["identity"]["name"] == "Bright Smile Dental Ltd"
    clients = next(d for d in m["datasets"] if d["id"] == "clients")
    assert clients["concept"] == "Customer" and clients["key"] == "ClientNo"
    bookings = next(d for d in m["datasets"] if d["id"] == "bookings")
    assert any(k["to_dataset"] == "clients" and k["coverage"] == 1 for k in bookings["links"])
    assert len(m["processes"]) == 1 and m["processes"][0]["source"] == "milestone dates" and m["processes"][0]["cases"] == 60
    assert any("Change of control" in f["title"] for f in m["findings"])
    assert "acme" not in (pack / "graph.json").read_text().lower()


def test_bad_files_are_reported_not_fatal(tmp_path):
    src = tmp_path / "s"
    src.mkdir()
    (src / "broken.xlsx").write_bytes(b"not a workbook")
    (src / "broken.pdf").write_bytes(b"%PDF-1.4 nope")
    (src / "empty.csv").write_text("")
    (src / "ok.csv").write_text("Customer_ID,Customer_Name\nC1,Alpha Ltd\nC2,Beta Ltd\n")
    m = pipeline.run(src, tmp_path / "o")
    status = {f["file"]: f["status"] for f in m["files"]}
    assert status["ok.csv"] == "read" and status["broken.xlsx"] == "failed" and status["broken.pdf"] == "failed"
    assert all(f["note"] for f in m["files"] if f["status"] != "read")


def test_no_files(tmp_path):
    with pytest.raises(ValueError):
        pipeline.run(tmp_path, tmp_path / "o")


@pytest.mark.parametrize("raw,safe", [("../../etc/passwd.csv", "passwd.csv"), ("C:\\deal\\a b.XLSX", "a b.XLSX"), ("..hidden.pdf", "hidden.pdf")])
def test_upload_names_cannot_leave_the_folder(raw, safe):
    assert store.safe_name(raw) == safe


@pytest.mark.parametrize("raw", ["run.sh", "old.xls", "old.doc", "", ".csv", "a.csv/.."])
def test_upload_rejects(raw):
    with pytest.raises(ValueError):
        store.safe_name(raw)


@pytest.mark.parametrize("slug", ["../x", "a/b", "", None, "A", "."])
def test_matter_slug(slug):
    assert store.get(slug) is None


def test_company_names_match():
    assert org_key("Mesa Steel Limited") == org_key("MESA STEEL LTD") == org_key("The Mesa Steel Ltd")


def test_redact():
    assert "@" not in redact("Write to jo.bloggs@example.co.uk") and "£1,200,000" in redact("worth £1,200,000")


def test_questions_use_the_ontology_vocabulary(acme):
    assert vocabulary(acme[0], "Who approves purchase orders?") == "approve purchase order"
