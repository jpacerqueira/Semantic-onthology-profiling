---
name: build-profiler-ui
description: Builds and changes the Business Profiler's NiceGUI pages, ECharts ontology graph and process maps. Use when editing profiler/ui, adding a tab, fixing chart layout or clicks, or changing the look of the app.
---

# Build the profiler UI

NiceGUI 4.2 on FastAPI. No separate front end.

## Pages

| Address | Page |
|---|---|
| `/?matter=<slug>` | Load files: upload, progress, what was found in each file |
| `/profile?matter=<slug>&tab=<tab>` | Business profile |
| `/pack/<slug>.zip`, `/healthz` | Download, health check |

Tabs: `summary`, `ontology`, `processes`, `data`, `documents`, `agents`. Everything a person can select has its own address: `node`, `lens`, `process`, `dataset`, `doc`. Tabs are links, so Back works.

## Rules

- Read `model.json` only. Never open the raw tables from the UI.
- Build HTML with `html()` from `theme.py` and pass **every value that came from a file through `esc()`**. Sanitising is off there, so escaping is the only protection.
- Load nothing from the internet. The font is in `ui/static`.
- Run profiling through `store.process()`, which uses a background thread. Poll with `ui.timer`.
- Show an empty state for a matter with no processes, tables or documents. Real deals have gaps.
- Write for lawyers: "what it touches", not "adjacent nodes".

## Look

Cool off-white page, white cards, deep green `#14573f` for the header and actions. Red, amber and grey mark severity only. In the graph, orange is work, blue is records, pink is organisations, and grey and red are papers. Solid lines are extracted, dashed inferred, dotted ambiguous. Styles are in one CSS string in `theme.py`.

## ECharts through NiceGUI

- **Clicks on graph nodes:** use `.on("chart:click", handler, ["name", "dataType"])`. `on_point_click` fails because nodes have no `value`.
- Use `"layout": "none"` with positions computed in Python, and `"preserveAspect": True`.
- Leave `labelLayout` out completely when labels must all show. Setting `hideOverlap` to false is not the same.
- Set `"animation": False`. It makes screenshots reliable.
- Give each node its id as `name` and put the readable text in `label.formatter`.
- **Focused view:** the chosen node in the centre, neighbours in a ring sorted by relation.
- **Process map:** the most common path is a straight line. Other steps sit above and below. Hide flows under 2% of cases.

## Check

Open every tab at 1440 px and 390 px wide. Click a node, use the search box, and reload the address you end on. Then use the verify-business-profiler skill to retake the screenshots.
