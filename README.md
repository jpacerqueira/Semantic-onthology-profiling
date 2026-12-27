# Business Profiler

Give it the Excel, CSV, PDF and Word files of a company. It works out what the business is, how its processes really run, and which statements its own data contradicts. The result is a business ontology: a graph with evidence behind every part, stored in a [KiroGraph](https://www.npmjs.com/package/kirograph) database that people and agents can query.

The example is a fictitious law firm, The Law M&A Experts LLP, reviewing **THE-ACME-CORP-LTD** for an acquisition. The company, its people and its files are invented.

![Summary of THE-ACME-CORP-LTD with findings, evidence and tested statements](docs/images/2-summary.png)

## Run it

You need Docker Desktop.

```sh
docker compose up --build
```

Open <http://localhost:8080>, choose **Open the sample deal**, then **Profile these files**. The 13 sample files take a few seconds. If port 8080 is taken, use `PORT=8090 docker compose up --build`.

`docker compose down` stops it and keeps your matters. `docker compose down -v` also deletes them.

## Page 1: Load files

Each deal is a matter with its own files. Drop files in, profile them, and see what was found in each one. A scan with no readable text is reported, not skipped.

![Load files page with 13 files and what was found in each](docs/images/1-load-files.png)

## Page 2: Business profile

### Ontology

Everything the profiler found and how it connects. Solid lines are stated in a file. Dashed lines were inferred. Dotted lines are ambiguous and need a person to check.

![Ontology graph of the business](docs/images/3-ontology.png)

Click any part to see what it means, what it touches and where it came from.

![The Customer concept and everything it touches](docs/images/4-ontology-customer.png)

### Processes

The real path of the work, rebuilt from event logs or from the dates in a table, and compared with the written procedure.

![Order to Cash process map and where the time goes](docs/images/5-process.png)

### Data

What each table holds, whether it is ready to use, and what it feeds. The semantic layer gives each figure one definition and the SQL that produces it.

![Data value and semantic layer](docs/images/6-data.png)

### Documents

Contracts, minutes and procedures with the clauses that matter in a sale marked in place.

![Master Supply Agreement with clauses marked](docs/images/7-documents.png)

### Agents

Live questions to KiroGraph's own tools. The answer on screen is what an agent receives.

![Asking KiroGraph about the business](docs/images/8-agents.png)

## What "profiling" means here

[profiling-definition.md](profiling-definition.md) lists several kinds of profiling. Each finding uses one of them:

| Lens | Borrowed from | Example in ACME |
|---|---|---|
| Behaviour | Behavioural profiling | 23 purchase orders above £10k were never approved |
| Performance | Software profiling: where does the time go? | 69% of Order to Cash is spent waiting for payment |
| Matching | Forensic profiling: do these belong together? | Mesa Steel Ltd is recorded twice |
| Data | Data profiling | Five invoices point at a customer that does not exist |
| Contracts | Reading the papers for what binds the business | The largest customer can leave if the company is sold |

The definition also warns about profiling people unfairly. This tool profiles the business and never individuals. When one person both created and approved an order, it reports how many times that happened, not who did it.

## KiroGraph as the database

KiroGraph is built for source code. A business has a similar shape, so the profiler writes each part of the business in KiroGraph's own terms:

| Business | KiroGraph | So this works |
|---|---|---|
| Step, and "leads to" | function, and `calls` | `kirograph_callers approve_purchase_order` gives the steps before it |
| Concept, such as Customer | class | `kirograph_impact Customer` gives what depends on it |
| Process, role, organisation, clause, table | module, interface, component, type alias, struct | `kirograph_path` connects a customer to a step |
| Finding | memory observation | `kirograph_mem_search litigation` |
| Documents and tables | documents and datasets, indexed by KiroGraph | `kirograph_docs_search`, `kirograph_data_query` |

KiroGraph itself is not modified. The app uses the published version 1.6.4.

### Connect an agent

While the app is running, add this to the MCP settings of your agent. The **Agents** tab shows it with the right matter filled in.

```json
{
  "mcpServers": {
    "business": {
      "command": "docker",
      "args": ["compose", "-f", "/path/to/Semantic-onthology-profiling/docker-compose.yml", "exec", "-T", "kirograph",
               "kirograph", "serve", "--mcp", "--path", "/workspace/matters/project-anvil/pack"]
    }
  }
}
```

### Take the pack with you

The **Agents** tab also downloads the pack as a zip:

```
AGENTS.md              how an agent should query it
ontology/*.md          every part of the business, with relations and evidence
documents/*.md         text of the documents
data/*.csv             the tables, with personal columns masked
contracts/*.yaml       a data contract for each table, and where the data breaks it
semantic_layer.json    metrics and their SQL
graph.json             the graph
ontology.ttl           the same graph as RDF
.kirograph/            the KiroGraph database
```

## How it works

```mermaid
flowchart LR
  F[Excel, CSV, PDF, Word] --> I[ingest]
  I --> T[tabular<br>types, keys, links]
  I --> D[documents<br>parties, clauses, statements]
  T --> P[process<br>steps, waits, skipped controls]
  D --> P
  T --> A[analysis<br>metrics and findings]
  D --> A
  P --> A
  A --> O[ontology]
  O --> K[(KiroGraph pack)]
  K --> U[UI]
  K --> G[Agents over MCP]
```

- `profiler/`: the engine, in Python. The words it recognises are in `lexicon.py`. Start there to teach it a new sector, clause or process.
- `profiler/ui/`: the two pages, in Python with NiceGUI.
- `bridge/`: a small server that runs KiroGraph and passes questions to it.
- `samples/`: the ACME files, and the script that generates them with the issues it plants.

To rebuild or extend this project, start with [transfer-skills/](transfer-skills/README.md). It holds the C4 architecture, the design knowledge and skills for AI agents.

### Tests

```sh
docker build --target dev -t business-profiler-dev . && docker run --rm business-profiler-dev
```

The tests check that every planted issue is found, recalculate key figures from the raw files, run the metric SQL, look for personal data in the export, and profile a second, unrelated business.

## Privacy

- The app listens on this machine only. It has **no login**, so do not publish the port.
- Processing uses no AI service, and nothing is sent anywhere. The KiroGraph container has no internet access.
- Names, emails, birth dates, salaries and user IDs in tables are replaced with codes in the profile and the pack. The codes differ for each matter. This hides identities but is not full anonymisation: a job title and start date can still point to someone.
- Email addresses and phone numbers are removed from document text. **Names inside document text are not.**
- The original files stay unmasked in the Docker volume.

## Limits

- It works by rules, in English. It finds the clauses and statements it has patterns for and misses unusual wording. It supports a lawyer's review and does not replace it.
- It does not read scans. Run them through OCR first.
- It does not read old `.xls` and `.doc` files. Save them as `.xlsx` and `.docx`.
- A process needs an event log (case, step, time) or a table with three or more progress dates.
- Amounts are shown in pounds. It does not convert currencies.

## Licences

This project uses the licence in [LICENSE](LICENSE). `profiler/kirograph_schema/` holds two schema files from KiroGraph (MIT, Davide De Sio). The font is Atkinson Hyperlegible Next (SIL Open Font License). Both licences are next to the files.
