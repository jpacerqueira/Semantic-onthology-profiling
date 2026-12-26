"""The profiler's vocabulary: what it knows about businesses in general.

Nothing here refers to a particular company. Extend these tables to teach it a new sector,
process or clause.
"""

from __future__ import annotations

import re

# ── Business concepts ────────────────────────────────────────────────────────
# concept -> (words that name it, what it is)
CONCEPTS: dict[str, tuple[tuple[str, ...], str]] = {
    "Customer": (("customer", "client", "buyer account", "debtor", "patient", "tenant", "guest", "member"), "Someone the business sells to or serves"),
    "Supplier": (("supplier", "vendor", "creditor", "subcontractor"), "Someone the business buys from"),
    "Product": (("product", "item", "sku", "article", "part", "service catalogue", "treatment"), "What the business makes, sells or provides"),
    "SalesOrder": (("sales order", "customer order", "order", "booking", "so"), "A customer's commitment to buy"),
    "Invoice": (("invoice", "bill"), "A request for payment"),
    "Payment": (("payment", "receipt", "remittance"), "Money received or paid"),
    "PurchaseOrder": (("purchase order", "po"), "The business's commitment to buy"),
    "Employee": (("employee", "staff", "worker", "personnel"), "A person who works for the business"),
    "Contract": (("contract", "agreement"), "A binding arrangement with another party"),
    "Claim": (("claim", "warranty claim", "complaint", "return"), "A customer's request to put something right"),
    "Shipment": (("shipment", "delivery", "consignment", "trip"), "Goods in transit"),
    "Asset": (("asset", "equipment", "vehicle", "machine", "fleet"), "Something the business owns and uses"),
    "Project": (("project", "job", "engagement", "matter"), "A piece of work with a start and an end"),
    "Ticket": (("ticket", "incident", "case"), "A request for help"),
    "Appointment": (("appointment", "visit", "consultation"), "A scheduled visit"),
    "Site": (("site", "location", "branch", "warehouse", "store"), "A place the business operates from"),
    "Stock": (("stock", "inventory"), "Goods held for sale or use"),
}
PARTY_CONCEPTS = {"Customer", "Supplier"}
PEOPLE_CONCEPTS = {"Employee"}

# ── Processes ────────────────────────────────────────────────────────────────
# name -> (signal words found in activity names, purpose)
PROCESSES: dict[str, tuple[tuple[str, ...], str]] = {
    "Order to Cash": (("order", "credit", "ship", "dispatch", "deliver", "invoice", "payment", "stock", "cash"), "Turns a customer order into cash"),
    "Procure to Pay": (("requisition", "purchase", "supplier", "goods", "match", "vendor", "pay"), "Buys goods and services and pays for them"),
    "Claim Handling": (("claim", "inspected", "assess", "decided", "credited", "refund", "settle", "warranty", "complaint"), "Resolves claims and complaints"),
    "Hire to Retire": (("hire", "onboard", "vacancy", "interview", "offer", "leaver", "payroll"), "Recruits, manages and pays staff"),
    "Issue Resolution": (("ticket", "triage", "escalate", "resolved", "incident"), "Answers requests for help"),
    "Patient Care": (("patient", "appointment", "check in", "treat", "diagnose", "discharge", "triage"), "Sees and treats patients"),
    "Loan Origination": (("application", "underwrite", "loan", "disburse", "decision"), "Decides and pays out loans"),
    "Transport Delivery": (("load", "depart", "arrive", "collect", "unload", "proof of delivery"), "Moves goods from place to place"),
}

# ── Sectors ──────────────────────────────────────────────────────────────────
SECTORS: dict[str, tuple[str, ...]] = {
    "Manufacturing": ("manufacture", "factory", "machine", "production", "raw material", "steel", "tooling", "casting", "assembly", "engineer", "bill of materials"),
    "Wholesale and distribution": ("distribute", "distribution", "warehouse", "stock", "sku", "wholesale", "reseller", "pallet"),
    "Retail": ("store", "till", "basket", "shopper", "retail", "loyalty", "footfall"),
    "Healthcare": ("patient", "clinic", "treatment", "dental", "dentist", "nurse", "diagnosis", "appointment", "surgery"),
    "Transport and logistics": ("freight", "haulage", "vehicle", "driver", "route", "depot", "consignment", "fleet", "trip"),
    "Software and technology": ("software", "subscription", "licence key", "saas", "api", "release", "hosting", "developer"),
    "Financial services": ("loan", "borrower account", "premium", "policyholder", "portfolio", "underwrite", "fund"),
    "Construction": ("contractor", "site works", "scaffold", "subcontractor", "build", "planning permission", "surveyor"),
    "Hospitality": ("guest", "room night", "restaurant", "menu", "booking", "hotel", "bar"),
    "Professional services": ("engagement", "timesheet", "billable", "consultant", "advisory", "fee earner"),
}

# ── Legal clauses ────────────────────────────────────────────────────────────
# (name, pattern, severity in an acquisition, why it matters, what to ask)
CLAUSES: list[tuple[str, str, str, str, str]] = [
    ("Change of control", r"change of control", "high",
     "The other side can act because the business is being sold.", "Will the counterparty give written consent or a waiver before completion?"),
    ("Exclusivity", r"\bexclusiv|shall not supply|non-compet", "medium",
     "It limits who the business can deal with, and may bind the buyer's group.", "Does the restriction extend to the buyer and its other companies?"),
    ("Unlimited liability", r"liabilit\w+[^.]{0,120}\b(unlimited|not limited|uncapped)|unlimited liability", "high",
     "One incident could cost more than the business is worth.", "What insurance covers this, and have any claims been made?"),
    ("Consent to assign", r"may not (assign|transfer|underlet)|without the prior written consent", "medium",
     "An asset sale would need this party's agreement. A share sale usually would not.", "Is the deal a share sale or an asset sale?"),
    ("Financial covenant", r"financial covenant|ratio of net debt|covenant[^.]{0,60}ratio", "medium",
     "Breaking the ratio is a default.", "What is the ratio at each of the last four test dates?"),
    ("Security over assets", r"\bdebenture\b|fixed and floating charge|\bcharge over\b", "medium",
     "The lender has first claim on the assets.", "Will the charges be released at completion?"),
    ("Fixed price", r"prices? (is|are) fixed|may not increase prices", "medium",
     "Rising costs cannot be passed on.", "What is the margin on this contract at today's input prices?"),
    ("Litigation", r"\b(claim issued|high court|litigation|legal proceedings|sued)\b", "high",
     "The buyer inherits the claim with the company.", "What do counsel and the insurer say about merits and cover?"),
    ("Pension deficit", r"(deficit.{0,80}pension|pension.{0,80}deficit)", "high",
     "The deficit stays with the company after the sale.", "What is the current deficit and the agreed recovery plan?"),
    ("No written contract", r"without a (written|signed) (contract|agreement)|no (written|signed) (contract|agreement)", "medium",
     "The other side can change price or walk away without notice.", "Can terms be agreed in writing before completion?"),
    ("Dilapidations", r"dilapidations|reinstate (it|the property)", "medium",
     "The tenant may owe repair costs at the end of the lease.", "What is the landlord's figure for repairs?"),
    ("Expiry", r"\bexpires? on\b", "low",
     "The arrangement ends on a fixed date.", "Is renewal agreed, and on what terms?"),
    ("Governing law", r"governed by the laws? of", "info",
     "Sets which courts and rules apply.", ""),
]

DOC_TYPES: list[tuple[str, str]] = [
    ("Information memorandum", r"information memorandum|vendor due diligence|teaser"),
    ("Lease", r"\blease\b"),
    ("Finance agreement", r"facility agreement|loan agreement|\bdebenture\b"),
    ("Board minutes", r"\bminutes\b"),
    ("Policy", r"\bpolicy\b"),
    ("Procedure", r"\bprocedure\b|work instruction|process guide|handbook"),
    ("Contract", r"\bagreement\b|\bcontract\b|terms and conditions"),
    ("Report", r"\breport\b|accounts|review"),
]
OPERATING_DOCS = {"Policy", "Procedure"}
CLAIM_DOCS = {"Information memorandum", "Report"}

LEGAL_FORMS = r"(?:Ltd|Limited|LTD|LIMITED|plc|PLC|LLP|Inc|LLC|GmbH|SARL|S\.A\.|B\.V\.|AG)"

# ── Columns ──────────────────────────────────────────────────────────────────
PERSONAL = r"(^|_)(contact|full|first|last|sur|fore|employee|patient|driver)_?name|e_?mail|phone|mobile|birth|dob|salary|wage|national_ins|passport|home_address|nino|bank_acc"
MONEY = r"amount|value|price|cost|total|gbp|eur|usd|fee|revenue|salary|spend|limit|rent"
QUANTITY = r"qty|quantity|units|count|volume|weight"
NOT_REVENUE = r"unit|price|cost|limit|salary"
PLANNED = r"due|promis|plan|target|expected|expir|birth|since|start|valid|renew|deadline|scheduled"
CASE = r"(^|_)(case|order|po|claim|ticket|trip|appointment|job|matter|process|instance|loan)_?(id|no|number|ref)$|^case$"
ACTIVITY = r"^(activity|event|step|action|task|stage|status_change|event_name|activity_name)$"
STAMP = r"time|date|stamp|when|at$"
ACTOR = r"^(user|user_?id|resource|operator|performed_by|actor|employee_?id|agent)$"
ROLE = r"role|team|department|function|job_title"

APPROVE = r"\b(approv|authoris|authoriz|sign off|release)"
CREATE = r"\b(create|raise|request|enter|draft|submit)"


def words(name: str) -> str:
    """'Order_Value_GBP' or 'OrderValueGBP' -> 'order value gbp'."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def singular(w: str) -> str:
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("sses", "xes", "ches", "shes")):
        return w[:-2]
    return w[:-1] if w.endswith("s") and not w.endswith(("ss", "us", "is")) else w


def camel(name: str) -> str:
    return "".join(p.capitalize() for p in words(name).split()) or "Thing"


def snake(name: str) -> str:
    return "_".join(words(name).split()) or "thing"


_SUFFIXES = ("isation", "ization", "ation", "ments", "ment", "ings", "ing", "als", "al", "ied", "ed", "er", "e", "y")


def stem(w: str) -> str:
    """A crude stem: enough to match 'approves' to 'approve' and 'shipment' to 'ship'."""
    w = singular(w)
    for suf in _SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w[:-1] if len(w) > 3 and w[-1] == w[-2] else w


STOP = set("the a an of to and or in on for by with against from is are be it its this that at as".split())


def stems(text: str) -> set[str]:
    return {stem(w) for w in words(text).split() if w not in STOP}
