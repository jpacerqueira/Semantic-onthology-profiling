# Knowledge

Contents: [the brief](#the-brief) · [decisions](#decisions) · [engine rules](#engine-rules) · [the sample deal](#the-sample-deal) · [KiroGraph facts](#kirograph-facts) · [lessons](#lessons) · [known gaps](#known-gaps)

## The brief

What the owner asked for, in order:

1. Study KiroGraph and say whether it helps a product that discovers the ontology and processes of a business from its data.
2. Build software that profiles a business from Excel, CSV, PDF and Word files. Use the definition of "profiling" in `profiling-definition.md` creatively.
3. Two pages. One loads and processes files. The other shows the ontology, the profiled information and the documents.
4. End with a semantic layer over the processes, and the business ontology as a graph.
5. Use KiroGraph as the database and output, so processes and agents can use the result and the value of the data becomes visible.
6. UI and data processing in Python. Runs with docker compose on Docker Desktop.
7. Invent the sources for THE-ACME-CORP-LTD. A fictitious law firm profiles it for an acquisition, for internal use.
8. A README with screenshots of the app in use. Commit the work.
9. Later: rename the law firm to **The Law M&A Experts LLP** everywhere, including the database and screenshots.

Everything lives in this repository.

## Decisions

| Decision | Why |
|---|---|
| KiroGraph stores the result. It does not discover it. | Its parsers only understand source code. It has no concept, case, step or waiting time. The discovery had to be built. |
| Write straight into KiroGraph's tables | A process is shaped like code: one step leads to the next as one function calls another. KiroGraph's tools then work unmodified. |
| Rules, not a language model | Deal files are confidential, results must be repeatable, and every finding must point at its evidence. |
| Five lenses: Behaviour, Performance, Matching, Data, Contracts | Taken from the definition of profiling: behavioural, software, forensic and data profiling, plus reading the papers. |
| Never profile individuals | The same definition warns about biased profiling. Same-person findings give counts, never identities. |
| Test what documents claim against the data | This is what a deal team pays for. A list of clauses alone is a search tool. |
| Processes come from logs, or from dates in a table | Many small companies have no event log, but a claims register with opened, inspected and decided dates is one. |
| One folder per deal, JSON for the UI, SQLite for agents | No database server to run. Deleting a deal is deleting a folder. |
| NiceGUI | The brief asked for a Python UI, and it draws interactive graphs without a front-end build. |
| No login, local port only | It is an internal tool on one machine. The README says not to publish the port. |

## Engine rules

The numbers below are the behaviour. Change one and results change.

### Reading files: `ingest.py`

- **Header row:** in the first 15 rows, the first row that is all distinct text and at least 80% as full as the fullest row. This skips report titles.
- **Types:** a column is dates if 90% parse, numbers if 95% parse after removing currency signs and commas. Columns with leading zeros stay text. `12/03/2026` is read as UK day first.
- **CSV:** separator is sniffed from `, ; tab |`. UTF-8 first, then cp1252.
- **PDF headings:** a line over 1.12 times the body font size. The largest text on page 1, if over 1.3 times, is the title.
- **PDF tables:** kept if at least 4 rows and 3 columns.
- **Scans:** no text lines at all gives `needs_ocr`.
- **Steps:** numbered lines or Word's List Number style.

### Tables: `tabular.py`

- **Concept:** the longest synonym found in the table name, then in the key column. Otherwise the table's own name in CamelCase.
- **Key:** a unique column that is not a date, decimal or personal. Scores 2 for looking like an identifier, 1 for sharing a word with the concept, 1 for being first. Needs 2.
- **Join:** at least 80% of distinct values exist in the other table's key. Integer columns also need a matching name. Same name gives `extracted`, over 95% gives `inferred`, the rest `ambiguous`.
- **Masking:** `person-` plus the first 8 hex characters of SHA-256 of salt and value. Applies to personal text columns, the staff key, everything that points at it, and the user column of logs. Other personal columns become empty.

### Processes: `process.py`

- **Event log:** a case column, a timestamp, a step column, and at least 1.5 rows per case. If no column is named like a step, a text column with 3 to 40 values that changes within a case.
- **Milestones:** a keyed table with 3 or more dates that are not plans (due, promised, start and so on), in order for 70% of rows.
- At least 5 cases, or it is ignored.
- **Time share:** the total wait before a step, divided by all waiting.
- **Match to a procedure:** at least 2 written steps and half of them must match. A match needs the step's own main verb and 66% of its words. So "creates the purchase order with an approved supplier" does not match Approve Purchase Order.
- **Skipped:** the case reached a later step without this one.
- **Same person:** one user on a create step and an approve step about the same thing.

### Findings: `analysis.py`

| Finding | Threshold | Severity |
|---|---|---|
| One customer or supplier dominates | 20% of value | high from 30%, else medium |
| Clause that matters in a sale | any match | set in the lexicon |
| Slow collection | 15% over invoice terms | medium |
| Skipped control | 2% of cases | medium for approvals and checks, else low |
| Same person creates and approves | any | high above 5% of cases |
| Repeated steps | 10% of cases | low |
| One step takes most of the time | 40% of waiting | low |
| Approval limit broken | any | high |
| Staff or revenue claim contradicted | 3% and 5% tolerance | medium |
| Duplicate company, broken link, unreadable file | any | medium |

Statements it can test: largest customer, days to collect, headcount, revenue, credit check on every order, and approval above a limit. Each ends as supported, contradicted or untested.

Sector is weighed from words in the files. It is `inferred` if the first is 1.25 times the second, otherwise `ambiguous`.

**Data value** is the plain average of four checks: values filled in, rows identified by a key, links that resolve, and a join to another table.

### Ontology: `ontology.py`

Node ids: `business`, `concept:Customer`, `process:order_to_cash`, `activity:order_to_cash.approve_order`, `role:`, `party:`, `document:`, `clause:<file>.<clause>`, `dataset:`.

Relations: runs, keeps records of, describes, records, refers to, handles, includes, leads to, performs, acts on, names, contains, involves, is a, sets the steps of.

Symbols are unique without regard to case, because KiroGraph finds things by name.

## The sample deal

`samples/generate_acme.py` writes 13 files with a fixed random seed (1949). The extract date is 30 November 2026, the buyer is Roadrunner Holdings plc and the project is Anvil.

| File | Holds |
|---|---|
| ACME ERP extract FY2026.xlsx | 36 customers, 16 suppliers, 17 products, 640 orders, 622 invoices, 360 purchase orders. Two sheets have title rows above the header. |
| HR staff list.xlsx | 64 staff |
| Warranty claims register.xlsx | 74 claims with four milestone dates |
| order_to_cash_events.csv, procure_to_pay_events.csv | 4,602 and 2,544 events: Case_ID, Activity, Timestamp, Role, User_ID |
| Information Memorandum, Master Supply Agreement, Facility Agreement, Lease (PDF) | Claims and clauses |
| Scanned side letter 2025-01-09.pdf | An image with no text, on purpose |
| Order to Cash Procedure, Procurement and Approval Policy, Board Minutes (Word) | Written steps, limits, litigation, pension |

Planted, and what the profiler reports:

| Planted | Reported |
|---|---|
| Memorandum says no customer is above 20% | Coyote Industries plc is 34% |
| Collected within 35 days | 45 days |
| 78 employees | 64 in the staff list |
| Every order passes a credit check | 98 of 634 approved without one |
| Purchase orders above £10,000 are approved | 23 of 84 were not, worth £402k |
| Nobody approves their own order | 45 cases |
| Revenue of £4.9m | **Supported**: £4.88m |
| Change of control in the largest contract and the bank loan | Both found |
| Mesa Steel Ltd and Mesa Steel Limited | Recorded twice |
| Invoices to customer C-999 | 5 rows, £38k |
| No warranty procedure | Found |
| Litigation, pension deficit, key supplier without a contract | All found |

Whole result: 85 nodes, 160 relations, 3 processes, 30 findings (9 high, 14 medium, 7 low). Metrics: revenue 4,882,176; largest customer 0.3419; supplier spend 2,758,231.69; largest supplier 0.5696; days to collect 45.25; unpaid invoices 711,097; staff 64.

Regenerating rewrites every Excel and Word file with new timestamps. To change one document, generate into a temporary folder and copy only that file.

## KiroGraph facts

Checked in the source and by running version 1.6.4.

- The database is `<project>/.kirograph/kirograph.db`. It runs its own migrations when it opens.
- The npm package contains the schemas in `dist/db/`. This project copies `schema.sql` and `memory-schema.sql` (MIT).
- **`callers` and `callees` follow only `calls` edges, one step.** `impact` follows all incoming edges. `path` ignores direction.
- `kirograph_node` with `detail: "full"` reads the file lines a node points at, so a node can be a section of a Markdown file.
- `sync` deletes nodes only for paths in its `files` table. Leave that table empty and the nodes survive. This was tested.
- YAML and JSON count as source code. Exclude them in the config.
- `kirograph docs reindex` and `kirograph data reindex` run in the project folder. `data/invoices.csv` becomes dataset `data-invoices` and table `data_rows_data_invoices`, all columns text.
- `kirograph_data_aggregate` takes `groupBy` as a list and `metrics` as `[{column, op}]`.
- MCP is `kirograph serve --mcp --path <dir>`: one JSON message per line over stdio.
- Every answer ends with a `[kirograph_metrics: ...]` line. Strip it before showing people.

| Tools | Switched on by |
|---|---|
| impact, status | `enableNavigation` |
| callers, callees | `trackCallSites` |
| path, hotspots | `enableCodeHealth` |
| mem_*, docs_*, data_* | `enableMemory`, `enableDocs`, `enableData` |

## Lessons

| What happened | Cause | What to do |
|---|---|---|
| Full-text search found nothing | KiroGraph matches `id` against a row number | Make each node's `id` its `rowid` as text. Keep the real id in `decorators` |
| Questions in plain English found nothing | Every word must match | Rewrite the question in the ontology's own words first: `vocabulary()` in `kiro.py` |
| `callers` was "not available" | It has its own setting, `trackCallSites` | See the table above |
| Clicking a graph node did nothing | NiceGUI's `on_point_click` needs a `value`, and graph nodes have none | Listen to `chart:click` and read `name` and `dataType` |
| The graph was squashed into a strip | ECharts stretches to the furthest node | `preserveAspect: True`, and place unconnected nodes apart |
| Labels piled up | A spring layout ignores label size | Push overlapping boxes apart after the layout |
| `kamada_kawai_layout` crashed | It needs scipy | Use `spring_layout` with a seed |
| "Pension deficit" was missed | The pattern stopped at the dot in "£1.1 million" | Use `.` and not `[^.]` where amounts can appear |
| The heading "Advisers" became part of the law firm's name | The name pattern ran across a line break | Allow spaces but not line breaks inside a name |
| THE-ACME-CORP-LTD was not recognised | Hyphens joined it into one word | Allow hyphens between the words of a name |
| "orders" became the query, not "order" | Both forms were in the vocabulary | Prefer the shortest form |
| A pipeline run stopped halfway | Output piped to a command that closed early | Do not pipe a long run into `head` |
| Screens looked unchanged after a fix | The profile had not been rebuilt, or the picture was taken too early | Wait for the finished state, then capture |

## Known gaps

- The file picker offers `.xlsm` and `.tsv`, but the engine reads only `.xlsx`, `.csv`, `.pdf` and `.docx`. Choosing the others shows an error message.
- English only, amounts shown in pounds, no currency conversion.
- No OCR.
- Names inside document text are not masked. Only emails and phone numbers are removed.
- Process durations have no SQL in the semantic layer. They come from the event log.
- An outside agent can search documents and tables only after the pack has been indexed. Opening the Agents tab does that.
- In the full graph some labels are hidden to avoid overlap. Focusing on a node shows them all.
