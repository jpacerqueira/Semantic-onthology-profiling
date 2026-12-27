"""Generate the fictitious deal room for THE-ACME-CORP-LTD.

Everything here is invented. The generator plants problems that a due diligence team would want
to find (see PLANTED at the bottom). The profiler never imports this module: it only sees files.

    python samples/generate_acme.py            # writes samples/THE-ACME-CORP-LTD/
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from docx import Document
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as PdfImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).parent / "THE-ACME-CORP-LTD"
R = random.Random(1949)
EXTRACT = date(2026, 11, 30)

FIRST = "Amelia Bilal Carys Dmitri Edie Farah Gethin Hana Idris Jonah Keira Lowri Mateo Nadia Owen Priya Quinn Rhys Saoirse Tomos Uma Viktor Wren Yusuf Zara".split()
LAST = "Abbott Banerjee Cole Dacosta Eze Finch Griffiths Hughes Ivanov Jones Kaur Lloyd Morgan Nwosu Okafor Price Qureshi Rees Shah Thomas Usman Vaughan Walsh Young".split()


def person() -> str:
    return f"{R.choice(FIRST)} {R.choice(LAST)}"


def between(a: date, b: date) -> date:
    return a + timedelta(days=R.randint(0, (b - a).days))


# ── Master data ──────────────────────────────────────────────────────────────

def master_data():
    names = ["Coyote Industries plc", "Painted Desert Mining Ltd", "Monument Valley Rail Ltd", "Bluebird Theatrical Ltd",
             "Tumbleweed Logistics Ltd", "Red Rock Quarries Ltd", "Cactus Garden Centres Ltd", "Sidewinder Automotive GmbH",
             "Mesa Verde Farms Ltd", "Canyon Bridge Contractors Ltd", "Prairie Dog Tunnelling Ltd", "Yucca Film Studios Ltd",
             "Saltbush Marine Ltd", "Juniper Playgrounds Ltd", "Dust Devil Couriers Ltd", "Ironwood Joinery Ltd",
             "Sagebrush Hotels Ltd", "Bighorn Outdoor Ltd", "Kestrel Aerospace Ltd", "Copperhead Electrical Ltd",
             "Agave Drinks Ltd", "Pronghorn Cycles Ltd", "Arroyo Water Ltd", "Buttes Demolition Ltd", "Gila Pumps SARL",
             "Hopi Ceramics Ltd", "Javelina Foods Ltd", "Lizard Point Climbing Ltd", "Mirage Events Ltd", "Ocotillo Fencing Ltd",
             "Palo Duro Plant Hire Ltd", "Quail Run Estates Ltd", "Rimrock Safety Ltd", "Scorpion Motorsport Ltd",
             "Tarantula Rigging Ltd", "Vulture Peak Drones Ltd"]
    customers = []
    for i, name in enumerate(names, 1):
        contact = person()
        customers.append({
            "Customer_ID": f"C-{i:03d}", "Customer_Name": name,
            "Country": "Germany" if "GmbH" in name else "France" if "SARL" in name else "United Kingdom",
            "Segment": R.choice(["Industrial", "Construction", "Leisure", "Transport"]),
            "Payment_Terms_Days": 30, "Credit_Limit_GBP": R.choice([10, 25, 50, 75]) * 1000 if i > 1 else 900000,
            "Contact_Name": contact,
            "Contact_Email": f"{contact.split()[0].lower()}@{name.split()[0].lower()}.example" if R.random() > .12 else None,
            "Customer_Since": between(date(2009, 1, 1), date(2025, 6, 1)),
        })
    sup = [("Mesa Steel Ltd", "Spring steel"), ("Pinnacle Coil Wire Ltd", "Spring steel"), ("Dry Gulch Castings Ltd", "Castings"),
           ("Flagstaff Fasteners Ltd", "Fasteners"), ("Desert Paint Company Ltd", "Coatings"), ("Rattlesnake Rubber Ltd", "Rubber"),
           ("Gulch Haulage Ltd", "Freight"), ("Sunset Packaging Ltd", "Packaging"), ("Hoodoo Chemicals Ltd", "Propellants"),
           ("Tucson Tooling Ltd", "Tooling"), ("Arch Energy Ltd", "Energy"), ("Dune Calibration Ltd", "Testing"),
           ("Mesa Steel Limited", "Spring steel"), ("Navajo Bearings Ltd", "Bearings"), ("Cliffside Cranes Ltd", "Plant hire"),
           ("Basin IT Services Ltd", "IT services")]
    suppliers = [{"Supplier_ID": f"S-{i:03d}", "Supplier_Name": n, "Category": c, "Country": "United Kingdom",
                  "Contact_Email": f"accounts@{n.split()[0].lower()}.example", "Approved": "Yes" if i != 13 else "No"}
                 for i, (n, c) in enumerate(sup, 1)]
    lines = {"Springs": ["Giant Leaf Spring", "Boot Spring Pair", "Compression Spring 90mm", "Torsion Spring Set", "Launch Coil"],
             "Anvils": ["Drop Anvil 50kg", "Drop Anvil 100kg", "Bench Anvil", "Farrier Anvil"],
             "Launch equipment": ["Rail Launcher", "Pneumatic Catapult", "Ramp Kit", "Harness Rig"],
             "Safety": ["Folding Parapet", "Warning Sign Set", "Impact Mat", "Crash Umbrella"]}
    products, n = [], 100
    for line, items in lines.items():
        for item in items:
            n += 1
            price = R.randint(60, 900) if line != "Launch equipment" else R.randint(1500, 5200)
            products.append({"SKU": f"ACM-{n}", "Product_Name": item, "Product_Line": line,
                             "Unit_Price_GBP": price, "Standard_Cost_GBP": round(price * R.uniform(.52, .71), 2)})
    depts = [("Production", "Machine Operator", 24), ("Production", "Production Planner", 3), ("Warehouse", "Warehouse Operative", 9),
             ("Sales", "Sales Administrator", 6), ("Finance", "Credit Controller", 1), ("Finance", "Accounts Payable Clerk", 3),
             ("Finance", "Finance Director", 1), ("Procurement", "Buyer", 4), ("Quality", "Quality Engineer", 4),
             ("Engineering", "Design Engineer", 6), ("Management", "Managing Director", 1), ("People", "HR Adviser", 2)]
    employees, k = [], 0
    for dept, title, count in depts:
        for _ in range(count):
            k += 1
            employees.append({"Employee_ID": f"E{k:03d}", "Full_Name": person(), "Department": dept, "Job_Title": title,
                              "Site": "Gulch Road" if R.random() > .22 else "Mesa Yard",
                              "Start_Date": between(date(2004, 1, 1), date(2026, 5, 1)),
                              "Date_of_Birth": between(date(1960, 1, 1), date(2004, 1, 1)),
                              "Annual_Salary_GBP": R.randint(25, 62) * 1000})
    return customers, suppliers, products, employees


# ── Order to cash ────────────────────────────────────────────────────────────

def order_to_cash(customers, products, employees):
    staff = {t: [e["Employee_ID"] for e in employees if e["Job_Title"] == t] for t in {e["Job_Title"] for e in employees}}
    weights = [0] + [R.uniform(.4, 1.8) for _ in customers[1:]]
    orders, invoices, events = [], [], []

    def ev(case, act, when, role):
        events.append({"Case_ID": case, "Activity": act, "Timestamp": when, "Role": role, "User_ID": R.choice(staff[role])})

    for i in range(1, 641):
        big = R.random() < .12
        cust = customers[0] if big else R.choices(customers, weights)[0]
        prod = R.choice(products)
        price = prod["Unit_Price_GBP"]
        target = R.uniform(14000, 34000) if big else R.lognormvariate(8.45, .62)
        qty = max(1, round(target / price))
        value = qty * price
        oid = f"SO-{26000 + i}"
        t = datetime.combine(between(date(2025, 12, 1), date(2026, 11, 26)), datetime.min.time()) + timedelta(hours=R.randint(8, 16), minutes=R.randint(0, 59))
        ordered = t
        steps = [("Receive Order", "Sales Administrator", 0)]
        if R.random() > .19:
            steps.append(("Check Credit", "Credit Controller", R.uniform(.3, 2)))
        if R.random() < .23:
            for _ in range(R.choice([1, 1, 2])):
                steps += [("Amend Order", "Sales Administrator", R.uniform(1, 4)), ("Check Credit", "Credit Controller", R.uniform(.5, 2))]
        steps.append(("Approve Order", "Finance Director" if value > 20000 else "Credit Controller", R.uniform(4, 11)))
        if prod["Product_Line"] in ("Springs", "Launch equipment"):
            steps.append(("Manufacture Goods", "Machine Operator", R.uniform(4, 9)))
        else:
            steps.append(("Reserve Stock", "Warehouse Operative", R.uniform(.2, 1)))
        steps += [("Ship Goods", "Warehouse Operative", R.uniform(1, 3)), ("Issue Invoice", "Sales Administrator", R.uniform(.5, 3)),
                  ("Receive Payment", "Credit Controller", R.gauss(61, 9) if cust["Customer_ID"] == "C-001" else R.gauss(44, 12))]
        stamp = {}
        for act, role, wait in steps:
            t = t + timedelta(days=max(wait, .05))
            if t.date() > EXTRACT:
                break
            stamp[act] = t
            ev(oid, act, t, role)
        orders.append({"Order_ID": oid, "Customer_ID": cust["Customer_ID"], "SKU": prod["SKU"], "Quantity": qty, "Order_Value_GBP": value,
                       "Order_Date": ordered.date(), "Promised_Date": ordered.date() + timedelta(days=14),
                       "Shipped_Date": stamp["Ship Goods"].date() if "Ship Goods" in stamp else None,
                       "Status": "Paid" if "Receive Payment" in stamp else "Invoiced" if "Issue Invoice" in stamp else "Open"})
        if "Issue Invoice" in stamp:
            d = stamp["Issue Invoice"].date()
            invoices.append({"Invoice_ID": f"INV-{71000 + i}", "Order_ID": oid, "Customer_ID": cust["Customer_ID"], "Invoice_Date": d,
                             "Due_Date": d + timedelta(days=30), "Paid_Date": stamp["Receive Payment"].date() if "Receive Payment" in stamp else None,
                             "Amount_GBP": value})
    for row in R.sample(invoices, 5):            # orphan references
        row["Customer_ID"] = "C-999"
    return orders, invoices, events


# ── Procure to pay ───────────────────────────────────────────────────────────

def procure_to_pay(suppliers, employees):
    staff = {t: [e["Employee_ID"] for e in employees if e["Job_Title"] == t] for t in {e["Job_Title"] for e in employees}}
    weights = [30] + [R.uniform(1.2, 4) for _ in suppliers[1:]]
    weights[12] = 4
    pos, events = [], []
    for i in range(1, 361):
        sup = R.choices(suppliers, weights)[0]
        value = round(R.lognormvariate(8.6, .8) * (1.25 if sup["Supplier_ID"] == "S-001" else .8), 2)
        pid = f"PO-{5000 + i}"
        t = datetime.combine(between(date(2025, 12, 1), date(2026, 11, 20)), datetime.min.time()) + timedelta(hours=R.randint(8, 16), minutes=R.randint(0, 59))
        raised = t
        buyer = R.choice(staff["Buyer"])
        same = R.random() < .12
        steps = [("Raise Requisition", "Production Planner", 0, None), ("Create Purchase Order", "Buyer", R.uniform(.5, 3), buyer)]
        if not (value > 10000 and R.random() < .27):
            steps.append(("Approve Purchase Order", "Finance Director" if value > 10000 and not same else "Buyer",
                          R.uniform(1, 5), buyer if same else None))
        steps += [("Receive Goods", "Warehouse Operative", R.uniform(5, 18), None),
                  ("Record Supplier Invoice", "Accounts Payable Clerk", R.uniform(1, 6), None),
                  ("Match Invoice", "Accounts Payable Clerk", R.uniform(1, 4), None)]
        if R.random() < .16:
            steps += [("Query Invoice", "Accounts Payable Clerk", R.uniform(2, 9), None), ("Match Invoice", "Accounts Payable Clerk", R.uniform(1, 4), None)]
        steps.append(("Pay Supplier", "Accounts Payable Clerk", R.uniform(14, 32), None))
        received = None
        for act, role, wait, user in steps:
            t = t + timedelta(days=max(wait, .05))
            if t.date() > EXTRACT:
                break
            if act == "Receive Goods":
                received = t.date()
            others = [u for u in staff[role] if u != buyer] or staff[role]
            events.append({"Case_ID": pid, "Activity": act, "Timestamp": t, "Role": role, "User_ID": user or R.choice(others)})
        pos.append({"PO_ID": pid, "Supplier_ID": sup["Supplier_ID"], "PO_Value_GBP": value, "PO_Date": raised.date(), "Received_Date": received})
    return pos, events


def warranty_claims(orders):
    rows = []
    shipped = [o for o in orders if o["Shipped_Date"] and o["Shipped_Date"] < date(2026, 9, 30)]
    for i, o in enumerate(R.sample(shipped, 74), 1):
        opened = o["Shipped_Date"] + timedelta(days=R.randint(5, 40))
        inspected = opened + timedelta(days=R.randint(3, 12))
        decided = inspected + timedelta(days=R.randint(9, 34))
        credited = decided + timedelta(days=R.randint(2, 9)) if R.random() < .68 else None
        clip = lambda d: d if d and d <= EXTRACT else None
        rows.append({"Claim_ID": f"WC-{300 + i}", "Order_ID": o["Order_ID"], "Fault": R.choice(["Coil fracture", "Release too early", "Release too late", "Surface rust", "Wrong size"]),
                     "Claim_Value_GBP": round(o["Order_Value_GBP"] * R.uniform(.1, .7), 2),
                     "Opened_Date": opened, "Inspected_Date": clip(inspected), "Decided_Date": clip(decided), "Credited_Date": clip(credited)})
    return rows


# ── Writers ──────────────────────────────────────────────────────────────────

def excel(path: Path, sheets: dict[str, list[dict]], titled: tuple[str, ...] = ()):
    with pd.ExcelWriter(path, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xl:
        for name, rows in sheets.items():
            pd.DataFrame(rows).to_excel(xl, sheet_name=name, index=False, startrow=3 if name in titled else 0)
    book = load_workbook(path)
    for name in sheets:
        ws = book[name]
        if name in titled:
            ws["A1"], ws["A2"] = f"THE-ACME-CORP-LTD: {name.replace('_', ' ')}", f"Extracted {EXTRACT:%d %B %Y}. Confidential."
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(30, max(len(str(c.value or "")) for c in col[:40]) + 2)
    book.save(path)


_ss = getSampleStyleSheet()
BODY = ParagraphStyle("b", parent=_ss["BodyText"], fontName="Times-Roman", fontSize=10.5, leading=14.5, spaceAfter=6)
HEAD = ParagraphStyle("h", parent=_ss["Heading2"], fontName="Times-Bold", fontSize=13, spaceBefore=12, spaceAfter=5)
TITLE = ParagraphStyle("t", parent=_ss["Title"], fontName="Times-Bold", fontSize=19, spaceAfter=14)


def pdf(path: Path, title: str, parts: list):
    flow = [Paragraph(title, TITLE)]
    for p in parts:
        if isinstance(p, tuple):
            flow.append(Paragraph(p[0], HEAD))
            flow += [Paragraph(x, BODY) for x in p[1:]]
        elif isinstance(p, list):
            t = Table(p, hAlign="LEFT", colWidths=[62 * mm] + [32 * mm] * (len(p[0]) - 1))
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .5, colors.grey), ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                                   ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"), ("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
            flow += [t, Spacer(1, 8)]
        else:
            flow.append(Paragraph(p, BODY))
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=25 * mm, rightMargin=25 * mm, topMargin=22 * mm, bottomMargin=22 * mm,
                      title=title, author="Fictitious sample").build(flow)


def word(path: Path, title: str, parts: list):
    doc = Document()
    doc.add_heading(title, 0)
    for p in parts:
        if isinstance(p, tuple):
            doc.add_heading(p[0], 1)
            for x in p[1:]:
                if isinstance(x, list):
                    for step in x:
                        doc.add_paragraph(step, style="List Number")
                else:
                    doc.add_paragraph(x)
        else:
            doc.add_paragraph(p)
    doc.save(path)


def documents(revenue: float):
    m, k = f"{revenue / 1e6:.1f}", f"{round(revenue / 1e5) * 100:,}"
    pdf(OUT / "Project Anvil - Information Memorandum.pdf", "Project Anvil: Information Memorandum", [
        "Prepared by the management of THE-ACME-CORP-LTD (the \"Company\") for Roadrunner Holdings plc (the \"Purchaser\"). Strictly private and confidential.",
        ("1. The business", "THE-ACME-CORP-LTD designs, manufactures and distributes engineered springs, anvils and launch equipment for industrial, construction and leisure customers. The Company is registered in England and Wales with company number 00194900 and its registered office is at Unit 7, Gulch Road, Bridgend CF31 0AA.",
         "The Company was incorporated in 1949. It operates from two sites, Gulch Road and Mesa Yard, and employs 78 people."),
        ("2. Customers and revenue", "In the twelve months to 30 November 2026 the Company generated revenue of £" + m + " million from a loyal and diversified customer base.",
         "No single customer accounts for more than 20% of revenue.",
         "Customer invoices are collected within 35 days on average."),
        ("3. Financial summary", "The table below is taken from the management accounts, which are unaudited."),
        [["GBP thousand", "FY2024", "FY2025", "FY2026"], ["Revenue", "4,120", "4,480", k], ["Gross profit", "1,565", "1,690", "1,860"],
         ["Operating profit", "410", "455", "530"], ["Net debt", "2,900", "3,250", "3,600"]],
        ("4. Operations", "Every order passes a credit check before approval. All purchase orders above £10,000 are approved by the Finance Director.",
         "The factory manufactures springs and launch equipment to order. Anvils and safety products are shipped from stock at the Mesa Yard warehouse."),
        ("5. Advisers", "The Law M&amp;A Experts LLP acts for the Purchaser. The Purchaser intends to acquire the entire issued share capital of the Company."),
    ])
    pdf(OUT / "Master Supply Agreement - Coyote Industries.pdf", "Master Supply Agreement", [
        "This agreement is dated 14 March 2023 and is made between THE-ACME-CORP-LTD (the \"Supplier\") and Coyote Industries plc (the \"Customer\").",
        ("1. Term", "This agreement continues for an initial term of four years from its date and expires on 13 March 2027 unless the parties agree a renewal in writing."),
        ("2. Supply and exclusivity", "The Supplier shall not supply launch equipment to any competitor of the Customer in the United Kingdom during the term. This exclusivity survives for twelve months after termination."),
        ("3. Price", "Prices are fixed for the initial term. The Supplier may not increase prices to reflect the cost of spring steel."),
        ("4. Change of control", "If the Supplier undergoes a change of control, the Customer may terminate this agreement on 30 days' written notice without liability to the Supplier."),
        ("5. Liability", "The Supplier's liability for injury, property damage and loss of profit arising from defective goods is unlimited."),
        ("6. Assignment", "The Supplier may not assign or transfer this agreement without the prior written consent of the Customer."),
        ("7. Governing law", "This agreement is governed by the law of England and Wales."),
    ])
    pdf(OUT / "Facility Agreement - Saguaro Bank.pdf", "Term Loan Facility Agreement", [
        "This agreement is dated 2 June 2024 and is made between THE-ACME-CORP-LTD (the \"Borrower\") and Saguaro Bank plc (the \"Lender\").",
        ("1. The facility", "The Lender makes available to the Borrower a term loan facility of £3,600,000 repayable on 1 June 2029."),
        ("2. Mandatory prepayment", "On a change of control of the Borrower the facility is cancelled and all outstanding loans, with accrued interest, become immediately due and payable."),
        ("3. Financial covenant", "The Borrower shall ensure that the ratio of net debt to EBITDA does not exceed 3.5 to 1, tested at each quarter end. A breach of this financial covenant is an event of default."),
        ("4. Security", "The Borrower grants a debenture containing a fixed and floating charge over all of its assets in favour of the Lender."),
        ("5. Governing law", "This agreement is governed by the law of England and Wales."),
    ])
    pdf(OUT / "Lease - Unit 7 Gulch Road.pdf", "Lease of Unit 7, Gulch Road", [
        "This lease is dated 1 October 2017 and is made between Hoodoo Estates Ltd (the \"Landlord\") and THE-ACME-CORP-LTD (the \"Tenant\").",
        ("1. Term and rent", "The term is ten years and expires on 30 September 2027. The annual rent is £186,000, payable quarterly in advance."),
        ("2. Assignment", "The Tenant may not assign or underlet the property without the prior written consent of the Landlord."),
        ("3. Repair", "The Tenant shall keep the property in good repair and shall reinstate it at the end of the term. A schedule of dilapidations was served on 4 August 2026."),
        ("4. Governing law", "This lease is governed by the law of England and Wales."),
    ])
    # A scan: pixels only, no text layer
    img = Image.new("RGB", (1240, 1754), "#f7f5ef")
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(30)
    for i, line in enumerate(["SIDE LETTER", "", "Coyote Industries plc to THE-ACME-CORP-LTD", "9 January 2025", "",
                              "We refer to the Master Supply Agreement dated 14 March 2023.", "", "The parties agree a retrospective rebate of 6% of annual",
                              "spend, payable each January and not shown on invoices.", "", "Signed for and on behalf of both parties."]):
        d.text((150, 200 + i * 58), line, fill="#22252b", font=font)
    img = img.rotate(.7, fillcolor="#e9e6dc")
    tmp = OUT / "_scan.png"
    img.save(tmp)
    SimpleDocTemplate(str(OUT / "Scanned side letter 2025-01-09.pdf"), pagesize=A4, leftMargin=0, rightMargin=0, topMargin=0, bottomMargin=0,
                      title="Scan", author="Fictitious sample").build([PdfImage(str(tmp), 190 * mm, 268 * mm)])
    tmp.unlink()

    word(OUT / "Order to Cash Procedure.docx", "Order to Cash Procedure", [
        "Owner: Sales, THE-ACME-CORP-LTD. Version 4, reviewed January 2024.",
        ("Purpose", "This procedure sets out how the Company turns a customer order into cash."),
        ("Procedure", "Follow the steps in order. No step may be skipped.", [
            "The Sales Administrator receives the order and records it in the ERP system.",
            "The Credit Controller checks the credit of the customer against the credit limit.",
            "The Credit Controller approves the order. Orders above £20,000 are approved by the Finance Director.",
            "The Warehouse Operative reserves stock, or the factory manufactures the goods.",
            "The Warehouse Operative ships the goods within 14 days of the order.",
            "The Sales Administrator issues the invoice on the day of shipment.",
            "The Credit Controller receives payment within 30 days of the invoice."]),
        ("Exceptions", "The Finance Director must record any exception in the exceptions register."),
    ])
    word(OUT / "Procurement and Approval Policy.docx", "Procurement and Approval Policy", [
        "Owner: Finance, THE-ACME-CORP-LTD. Version 2, reviewed March 2022.",
        ("Policy", "All purchase orders above £10,000 must be approved by the Finance Director before they are sent to the supplier.",
         "The person who creates a purchase order must not approve it."),
        ("Procedure", [
            "The Production Planner raises a requisition.",
            "The Buyer creates the purchase order with an approved supplier.",
            "The Finance Director or a second Buyer approves the purchase order.",
            "The Warehouse Operative receives the goods and signs the delivery note.",
            "The Accounts Payable Clerk records the supplier invoice.",
            "The Accounts Payable Clerk matches the invoice to the purchase order and the delivery note.",
            "The Accounts Payable Clerk pays the supplier at the end of the month."]),
    ])
    word(OUT / "Board Minutes 2026-09-17.docx", "Minutes of a meeting of the board of directors", [
        "THE-ACME-CORP-LTD. Held at Gulch Road on 17 September 2026.",
        ("1. Litigation", "The board noted the claim issued against the Company in the High Court by Lizard Point Climbing Ltd for personal injury following the early release of a Pneumatic Catapult. The amount claimed is £640,000. The insurer has reserved its position."),
        ("2. Pension scheme", "The actuary reported a deficit of £1.1 million in the defined benefit pension scheme at the last valuation."),
        ("3. Key supplier", "The board noted that most spring steel is bought from Mesa Steel Ltd without a written contract."),
        ("4. Sale of the Company", "The board approved the release of the information memorandum to Roadrunner Holdings plc."),
    ])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.iterdir():
        old.unlink()
    customers, suppliers, products, employees = master_data()
    orders, invoices, o2c = order_to_cash(customers, products, employees)
    pos, p2p = procure_to_pay(suppliers, employees)
    excel(OUT / "ACME ERP extract FY2026.xlsx", {"Customers": customers, "Suppliers": suppliers, "Products": products,
                                                 "Sales_Orders": orders, "Invoices": invoices, "Purchase_Orders": pos}, titled=("Customers", "Invoices"))
    excel(OUT / "HR staff list.xlsx", {"Employees": employees})
    excel(OUT / "Warranty claims register.xlsx", {"Warranty_Claims": warranty_claims(orders)})
    for name, rows in (("order_to_cash_events.csv", o2c), ("procure_to_pay_events.csv", p2p)):
        df = pd.DataFrame(rows).sort_values("Timestamp")
        df["Timestamp"] = df["Timestamp"].dt.strftime("%Y-%m-%d %H:%M")
        df.to_csv(OUT / name, index=False)
    inv = pd.DataFrame(invoices)
    documents(float(inv.Amount_GBP.sum()))
    print("revenue", inv.Amount_GBP.sum(), "top", inv.groupby("Customer_ID").Amount_GBP.sum().max() / inv.Amount_GBP.sum())
    print(*sorted(p.name for p in OUT.iterdir()), sep="\n")


# What a reviewer should expect the profiler to surface. tests/test_acme.py checks each one.
PLANTED = [
    "One customer is far above the 20% the memorandum claims",
    "Invoices are collected later than the memorandum claims",
    "Headcount in the memorandum differs from the HR list",
    "Orders shipped without a credit check",
    "Purchase orders above the threshold without approval",
    "The same user creates and approves purchase orders",
    "Change of control rights in the largest customer contract and the bank facility",
    "Duplicate supplier (Mesa Steel Ltd / Mesa Steel Limited)",
    "Invoices that point at a customer that does not exist",
    "A scanned PDF with no readable text",
    "A warranty process nobody documented",
    "Litigation, a pension deficit and a key supplier with no written contract in the board minutes",
]

if __name__ == "__main__":
    main()
