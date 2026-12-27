---
name: export-to-kirograph
description: Writes a non-code graph, such as a business ontology or process map, into a KiroGraph 1.6.4 database so its MCP tools (callers, impact, path, search, memory) work on it. Use when changing profiler/pack.py or bridge/, or when storing any domain graph in KiroGraph.
---

# Export a graph to KiroGraph

In this project the work is in `profiler/pack.py` (writes the pack) and `bridge/server.mjs` (serves it).

## Map the domain to code

| Domain | Node kind | Relation | Edge kind |
|---|---|---|---|
| Business | `namespace` | leads to | `calls` |
| Concept | `class` | includes, runs, contains | `contains` |
| Process | `module` | refers to, handles, acts on, performs | `references` |
| Step | `function` | is a | `implements` |
| Role, organisation | `interface`, `component` | describes | `type_of` |
| Clause, table, document | `type_alias`, `struct`, `file` | | |

Put the original type in `decorators` and the original relation in the edge's `metadata`, so nothing is lost.

Name concepts in CamelCase and steps in snake_case. KiroGraph links those words in documents to nodes by itself. Names must be unique without regard to case.

## Write the pack

1. Write each node as a `##` section in `ontology/*.md` and record its first and last line.
2. Create `.kirograph/kirograph.db` from the package's own `schema.sql` and `memory-schema.sql`.
3. Insert nodes. **Set `rowid` to 1, 2, 3… and `id` to the same number as text.** Full-text search returns nothing otherwise.
4. Fill `nodes_fts` from `nodes`, with the same `rowid`.
5. Insert edges with `confidence` (`extracted`, `inferred` or `ambiguous`) and `confidence_score`.
6. Insert findings into `mem_observations` and `mem_fts`, and link them to nodes in `mem_links` by `qualified_name`.
7. **Leave the `files` table empty**, or `kirograph sync` may delete the nodes.
8. Write source text to `documents/*.md` and tables to `data/*.csv`. KiroGraph indexes those itself.
9. Build in `pack.new`, then rename it to `pack`.

## Config

```json
{
  "version": 1,
  "exclude": ["contracts/**", "**/*.json", "**/*.yaml", "**/*.yml", "**/.kirograph/**"],
  "enableDocs": true, "docsInclude": ["documents/**/*.md"],
  "enableData": true, "dataInclude": ["data/**/*.csv"],
  "enableMemory": true, "enableNavigation": true, "trackCallSites": true, "enableCodeHealth": true
}
```

## Serve it

- Run `kirograph docs reindex` and `kirograph data reindex` in the pack once, then `kirograph serve --mcp --path <pack>`.
- Keep one process per pack. Restart it when the database file's inode changes, which means the pack was replaced.
- Accept only tool names matching `^kirograph_\w+$` and pack names from a strict pattern. The bridge does not check who is calling, so never publish its port.
- Keep the database on a named Docker volume. It uses WAL mode.
- To download a pack that may be open, copy the database with SQLite's backup function, not a file copy.

## Check

```sh
docker compose exec -T app python - < transfer-skills/skills/verify-business-profiler/scripts/check_live.py
```

Then ask by hand. `kirograph_context` needs every word to match, so ask `approve purchase order`, not a sentence.

After changing the KiroGraph version, repeat the search check and run `kirograph sync` on a copy of a pack. Both depend on internal behaviour that may change.
