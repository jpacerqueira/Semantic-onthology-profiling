# Architecture

The Business Profiler reads the files of a company and produces a business ontology in a KiroGraph database. Two containers share one volume. There is no AI service, no login and no external database.

The [C4 model](https://c4model.com) below goes from the outside in: context, containers, components, code. Two more views show deployment and what happens over time.

## C4 level 1: System context

```mermaid
C4Context
  title System context: Business Profiler
  Person(lawyer, "Deal team", "Lawyers at The Law M&A Experts LLP reviewing a target")
  System_Ext(room, "Seller's files", "Excel, CSV, PDF and Word files, uploaded by hand")
  System(profiler, "Business Profiler", "Profiles a business from its files and serves its ontology")
  System_Ext(agent, "AI agent", "Any MCP client, such as an IDE assistant")
  Rel(lawyer, profiler, "Loads files, reads the profile", "Browser")
  Rel(agent, profiler, "Queries the ontology", "MCP over stdio")
  Rel(lawyer, room, "Receives from the seller")
  UpdateRelStyle(lawyer, room, $offsetX="-65", $offsetY="-30")
  UpdateRelStyle(agent, profiler, $offsetX="-50", $offsetY="-35")
  UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

## C4 level 2: Containers

```mermaid
C4Container
  title Containers: Business Profiler
  Person(lawyer, "Deal team", "Reviews a target")
  System_Ext(agent, "AI agent", "MCP client on the same machine")
  Container_Boundary(bp, "Business Profiler, docker compose") {
    Container(app, "app", "Python 3.13, NiceGUI, pandas", "Two-page UI and the profiling engine")
    Container(kiro, "kirograph", "Node 22, KiroGraph 1.6.4", "HTTP bridge in front of KiroGraph's MCP server")
    ContainerDb(vol, "matters volume", "Files and SQLite", "Per matter: sources, model.json and the KiroGraph pack")
  }
  Rel(lawyer, app, "Uses", "HTTP, 127.0.0.1:8080")
  Rel(agent, kiro, "Asks", "MCP via docker compose exec")
  Rel(app, kiro, "Asks", "HTTP POST /call, port 7070")
  Rel(app, vol, "Writes profile and pack")
  Rel(kiro, vol, "Indexes and queries")
  UpdateRelStyle(app, kiro, $offsetX="-45", $offsetY="-25")
  UpdateRelStyle(app, vol, $offsetX="-150", $offsetY="10")
  UpdateRelStyle(kiro, vol, $offsetX="15", $offsetY="10")
  UpdateLayoutConfig($c4ShapeInRow="2", $c4BoundaryInRow="1")
```

The `app` container is the only one with a published port. The `kirograph` container sits on an internal network with no route to the internet.

## C4 level 3: Components of the app

Drawn as a flowchart because Mermaid's C4 diagrams become hard to read with this many parts. Arrows show the flow of data.

```mermaid
flowchart TB
  subgraph ui["profiler/ui: NiceGUI"]
    main["__main__.py<br>routes, /healthz, /pack/{slug}.zip"]
    load["load.py<br>page 1: files and progress"]
    prof["profile.py + charts.py<br>page 2: six tabs"]
    kc["kiro.py<br>client of the bridge"]
  end
  store["store.py<br>matters, safe names, background job"]
  pipe["pipeline.py<br>seven stages, writes model.json"]
  subgraph engine["profiler: the engine"]
    ingest["ingest.py<br>files to tables and sections"]
    tab["tabular.py<br>types, keys, joins, masking, contracts"]
    docs["documents.py<br>types, parties, clauses, statements"]
    proc["process.py<br>steps, waits, variants, conformance"]
    ana["analysis.py<br>identity, metrics, verdicts, findings"]
    onto["ontology.py<br>nodes, relations, layout"]
    pack["pack.py<br>KiroGraph database and files"]
    lex["lexicon.py<br>all the vocabulary and patterns"]
  end
  vol[("matters volume")]
  bridge["kirograph container"]

  main --> load & prof
  load --> store --> pipe --> ingest
  ingest --> tab & docs
  tab --> proc & ana & docs
  docs --> proc & ana
  proc --> ana --> onto --> pack --> vol
  lex -.-> tab & docs & proc & ana
  pipe -->|model.json| vol
  vol -->|model.json| prof
  prof --> kc --> bridge
```

## C4 level 4: Code

The data structures that pass between engine modules.

```mermaid
classDiagram
  direction LR
  class FileReport {
    file, kind, size, sha256
    status: read, needs_ocr, failed
    note
  }
  class TableSource {
    file, name, origin
    frame: DataFrame
  }
  class DocSource {
    file, title, kind, pages
  }
  class Section {
    heading, text, page
    steps: list
  }
  class Dataset {
    id, name, file, origin
    concept, key, is_log
    completeness
    money() dates() link_to()
  }
  class Column {
    name, type, meaning
    null_pct, distinct, unique
    personal
  }
  class Link {
    column, to_dataset, to_column
    coverage, orphans, confidence
  }
  class Process {
    id, name, purpose, source
    cases, median_days, p90_days
    variants, same_person
    document, undocumented
  }
  class Activity {
    name, cases, roles
    wait_days, time_share, position
    documented
  }
  class Check {
    step, activities
    skipped, reached, examples
  }
  class Clause {
    id, name, severity
    why, ask, file, quotes
  }
  class Party {
    key, name, roles, files
    match, is_target
  }
  class Analysis {
    identity, metrics
    statements, findings
    data_value()
  }
  FileReport o-- TableSource
  FileReport o-- DocSource
  DocSource *-- Section
  TableSource ..> Dataset : profile()
  Dataset *-- Column
  Dataset *-- Link
  Dataset ..> Process : discover()
  Process *-- Activity
  Process *-- Check
  DocSource ..> Clause : clauses()
  DocSource ..> Party : parties()
  Analysis o-- Dataset
  Analysis o-- Process
  Analysis o-- Clause
  Analysis o-- Party
```

## Deployment

```mermaid
C4Deployment
  title Deployment: one machine
  Deployment_Node(host, "Laptop", "Docker Desktop") {
    Deployment_Node(out, "Network: outside", "bridge, publishes 127.0.0.1:8080") {
      Container(app, "app", "python:3.13-slim, uid 1000", "Also joined to the inside network")
    }
    Deployment_Node(in, "Network: inside", "internal, no internet") {
      Container(kiro, "kirograph", "node:22-slim, uid 1000", "Port 7070, not published")
    }
    Deployment_Node(st, "Docker storage", "named volume") {
      ContainerDb(vol, "matters", "/workspace", "Mounted by both containers")
    }
  }
  Rel(app, kiro, "HTTP")
  Rel(app, vol, "Mounts")
  Rel(kiro, vol, "Mounts")
  UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

| Choice | Reason |
|---|---|
| Named volume, not a folder from macOS | KiroGraph opens SQLite in WAL mode, which is unreliable on shared Docker Desktop folders |
| Both containers run as uid 1000 | Both write to the same volume |
| `127.0.0.1` in the port mapping | The app has no login and holds confidential files |
| `init: true` on `kirograph` | The bridge starts child processes that need reaping |

## What happens when files are profiled

```mermaid
sequenceDiagram
  actor L as Deal team
  participant U as UI page 1
  participant S as store
  participant P as pipeline
  participant V as matters volume
  L->>U: Drop files
  U->>S: safe_name(), save to sources/
  L->>U: Profile these files
  U->>S: process(matter)
  S->>P: run() in a background thread
  loop Seven stages
    P-->>U: stage and note, polled every 0.2 s
  end
  P->>V: pack.new/ written in full
  P->>V: rename pack.new to pack
  P->>V: model.json
  U-->>L: Open the business profile
```

## What happens when someone asks a question

```mermaid
sequenceDiagram
  participant A as UI Agents tab
  participant B as bridge
  participant K as kirograph serve --mcp
  participant D as kirograph.db
  A->>B: POST /call {matter, tool, args}
  B->>B: Validate names, read the inode of the database
  alt First question, or files were profiled again
    B->>D: kirograph docs reindex, then data reindex
    B->>K: Start, initialize
  end
  B->>K: tools/call over stdio
  K->>D: Query
  K-->>B: Text
  B-->>A: {text, failed}
```

An external agent skips the bridge. It runs `docker compose exec -T kirograph kirograph serve --mcp --path /workspace/matters/<slug>/pack` and speaks MCP directly. Documents and tables are searchable that way only after the bridge has indexed the pack once, which opening the Agents tab does.

## Storage

```
/workspace/matters/<slug>/
  matter.json            name and creation date
  sources/               the original files, unmasked
  .salt                  random, per matter, used to mask people
  model.json             everything the UI shows
  pack/                  what agents get, masked
    AGENTS.md  graph.json  ontology.ttl  semantic_layer.json
    ontology/*.md  documents/*.md  data/*.csv  contracts/*.yaml
    .kirograph/config.json  .kirograph/kirograph.db
```

The tables of `kirograph.db` that matter here. The app writes `nodes`, `edges`, the `mem_` tables and their search indexes. KiroGraph fills `doc_sections` from `documents/*.md`, and the `data_` tables from `data/*.csv`, with the rows of each file in its own `data_rows_data_<name>` table.

```mermaid
erDiagram
  nodes ||--o{ edges : "source, target"
  nodes ||--|| nodes_fts : "rowid"
  mem_sessions ||--o{ mem_observations : "session_id"
  mem_observations ||--o{ mem_links : "observation_id"
  nodes ||--o{ mem_links : "qualified_name"
  data_datasets ||--o{ data_columns : describes
  nodes {
    text id "the row number, as text"
    text kind "function, class, module..."
    text name "approve_order"
    text qualified_name "Business::Process::step"
    text file_path "ontology/processes.md"
    int start_line
    int end_line
    text decorators "business type and id"
  }
  edges {
    text source
    text target
    text kind "calls, contains, references..."
    text metadata "business relation and note"
    text confidence "extracted, inferred, ambiguous"
    real confidence_score
  }
  mem_observations {
    text id "finding-f01"
    text content
    text kind "error or pattern"
    text tags
  }
  doc_sections
```

## Technology

| Layer | Technology | Version | Why this one |
|---|---|---|---|
| UI | NiceGUI, on FastAPI | 4.2.0 | A full UI in Python, with no separate front-end build |
| Charts | ECharts, through NiceGUI | bundled | Draws both the graph and the process maps, and works offline |
| Tables | pandas, openpyxl | 3.1.2, 3.1.5 | |
| PDF | pdfplumber | 0.11.11 | Gives font sizes, which reveal headings, and extracts tables |
| Word | python-docx | 1.2.0 | Gives heading and list styles |
| Graph layout | networkx | 3.7 | Seeded, so the same matter draws the same picture |
| HTTP client | httpx | below 1 | Async calls to the bridge |
| Graph database | KiroGraph on SQLite | 1.6.4 | Ready-made graph tools for agents over MCP |
| Bridge | Node, no dependencies | 22.16 or later | KiroGraph needs Node |
| Tests and sample | pytest, reportlab, pillow | 9.2.0, 5.2.0, 13.0.0 | In the `dev` image only |
| Font | Atkinson Hyperlegible Next | 6.0.0 | Readable, open licence, served locally |

## Rules the design keeps

1. **The engine knows nothing about ACME.** Vocabulary lives in `lexicon.py`. A test profiles an unrelated business.
2. **Every finding carries evidence:** file, place and text.
3. **Every relation says how sure it is:** extracted, inferred or ambiguous.
4. **Profile the business, never a person.** Findings report counts, not who.
5. **Nothing personal from tables leaves `sources/`.** `model.json` and `pack/` hold masked values only.
6. **One bad file never stops a matter.** It is reported with a reason.
7. **A reader never sees half a pack.** It is built beside the old one, then renamed.
8. **The UI reads `model.json` only.** It never touches the raw tables.
