---
name: rebuild-business-profiler
description: Rebuilds the Business Profiler from scratch - a Python app that turns a company's Excel, CSV, PDF and Word files into a business ontology stored in KiroGraph, run with docker compose. Use when asked to rebuild, recreate or port this application.
disable-model-invocation: true
---

# Rebuild the Business Profiler

Read these first. They hold the facts this skill refers to:

- `transfer-skills/KNOWLEDGE.md`: the brief, the exact engine rules, the sample deal, the lessons
- `transfer-skills/ARCHITECTURE.md`: structure, data types, storage, versions

If the original source is available, use it as the reference. Build in this order. Do not start a step until the check of the one before passes.

```
- [ ] 1. Containers
- [ ] 2. Sample deal
- [ ] 3. Reading files
- [ ] 4. Tables
- [ ] 5. Processes and documents
- [ ] 6. Analysis
- [ ] 7. Ontology and pipeline
- [ ] 8. KiroGraph pack and bridge
- [ ] 9. UI
- [ ] 10. Tests, screenshots, README
```

## 1. Containers

One `Dockerfile` with stages `base`, `dev` (adds pytest, reportlab, pillow) and `app`. uid 1000, `/workspace` owned by it, health check on `/healthz`. `bridge/Dockerfile` from `node:22-slim` with `kirograph@1.6.4`. In `docker-compose.yml`: port on `127.0.0.1` only, the bridge on an `internal` network, one named volume.

**Check:** both images build, and `kirograph --version` runs in the bridge image.

## 2. Sample deal

`samples/generate_acme.py`, seeded. Write the 13 files and plant every issue listed in KNOWLEDGE.md. Compute the memorandum's revenue from the data, so one claim comes out as supported.

**Check:** largest customer near 34% of revenue, and one PDF with no text layer.

## 3. Reading files

`ingest.py`: every file becomes tables, documents or both, with a status of `read`, `needs_ocr` or `failed`.

**Check:** a corrupt file gives `failed` with a reason and the others are still read.

## 4. Tables

`lexicon.py` for all vocabulary, `tabular.py` for types, keys, joins, masking and contracts. Nothing in either may mention ACME.

**Check:** invoices join to orders at 100% and to customers at 97%, with 5 orphans.

## 5. Processes and documents

`process.py` and `documents.py`. Party matching ignores Ltd and Limited, case and hyphens.

**Check:** three processes, Claim Handling among them, found from dates alone. Both procedures matched to the right process. Change of control found in two contracts.

## 6. Analysis

`analysis.py`: metrics with SQL, identity, verdicts on statements, findings. Every finding has evidence, a reason it matters and a question to ask.

**Check:** the "Planted, and what the profiler reports" table in KNOWLEDGE.md, line by line. Recalculate at least the largest customer and the unapproved orders straight from the raw files.

## 7. Ontology and pipeline

`ontology.py` builds nodes and relations. `pipeline.py` runs seven stages with a progress callback and writes `model.json`. `store.py` keeps one folder per matter and runs one job at a time for each.

**Check:** `python -m profiler.pipeline samples/THE-ACME-CORP-LTD /tmp/out` gives about 85 nodes and 160 relations. Counts may differ a little. Figures that come from the raw data may not.

## 8. KiroGraph pack and bridge

Follow the export-to-kirograph skill.

**Check:** real answers from `kirograph_callers`, `kirograph_context` and `kirograph_docs_search`, and nodes still there after `kirograph sync`.

## 9. UI

Follow the build-profiler-ui skill.

**Check:** in a real browser, load the sample, profile it, open every tab, click a graph node, ask a question, download the pack. No console errors.

## 10. Tests, screenshots, README

Follow the verify-business-profiler skill. Include a test with a different business, such as a dental clinic with semicolon CSVs. It proves the engine is not tuned to ACME.

State the limits in the README: rules only, English, no OCR, no login, names in document text not masked.
