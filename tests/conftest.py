import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from profiler import pipeline  # noqa: E402

ACME = Path(__file__).parent.parent / "samples" / "THE-ACME-CORP-LTD"


@pytest.fixture(scope="session")
def acme(tmp_path_factory):
    out = tmp_path_factory.mktemp("acme")
    return pipeline.run(ACME, out), out / "pack"


@pytest.fixture(scope="session")
def clinic(tmp_path_factory):
    """A different business in different words, to show nothing is tuned to ACME."""
    from docx import Document

    src = tmp_path_factory.mktemp("clinic_src")

    def table(name, head, rows):
        with open(src / name, "w", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(head)
            w.writerows(rows)

    table("clients.csv", ["ClientNo", "Client Name", "Email", "Town"], [[f"CL{i:03}", f"Client {i} Ltd", f"office{i}@example.com", "Leeds"] for i in range(1, 21)])
    table("bookings.csv", ["BookingRef", "ClientNo", "Fee", "Requested On", "Confirmed On", "Completed On"],
          [[f"BK{i:04}", f"CL{i % 20 + 1:03}", 100 + i, f"{i % 27 + 1:02}/03/2026", f"{i % 27 + 1:02}/04/2026", f"{i % 27 + 1:02}/05/2026"] for i in range(60)])
    d = Document()
    d.add_heading("Service Agreement", 0)
    d.add_paragraph('This agreement is made between Bright Smile Dental Ltd (the "Company") and Client 3 Ltd (the "Customer").')
    d.add_heading("Termination", 1)
    d.add_paragraph("The Customer may terminate on a change of control of the Company.")
    d.save(src / "agreement.docx")
    out = tmp_path_factory.mktemp("clinic")
    return pipeline.run(src, out), out / "pack"
