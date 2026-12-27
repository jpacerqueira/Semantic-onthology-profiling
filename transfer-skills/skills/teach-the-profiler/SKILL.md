---
name: teach-the-profiler
description: Extends what the Business Profiler recognises - sectors, business concepts, processes, legal clauses, testable statements, personal-data columns and findings. Use when the profiler misses something in a file, names something wrongly, or needs to support a new industry or contract term.
---

# Teach the profiler

Most changes are one line in `profiler/lexicon.py`.

| To recognise | Edit | Shape |
|---|---|---|
| A sector | `SECTORS` | name → words found in its files |
| A kind of record | `CONCEPTS` | CamelCase name → (words that name it, one-line meaning) |
| A process | `PROCESSES` | name → (words in its step names, purpose) |
| A clause | `CLAUSES` | (name, pattern, severity, why it matters, what to ask) |
| A document type | `DOC_TYPES` | (name, pattern). Order matters: the first match wins |
| A personal column | `PERSONAL` | pattern on the snake_case column name |
| A log column | `CASE`, `ACTIVITY`, `STAMP`, `ACTOR`, `ROLE` | pattern on the snake_case column name |
| A plan, not an event | `PLANNED` | words such as due or promised |

Two need code as well:

- **A statement to test:** add the pattern to `STATEMENTS` in `documents.py`, then the comparison to `_test()` in `analysis.py`. Return a verdict of supported or contradicted, with what was found. Leave it untested if the data cannot answer.
- **A finding:** add it to `_find()` in `analysis.py` with `_add()`. It needs a severity, a lens, a title with the figure in it, why it matters, a question for the seller, evidence, and the nodes it concerns.

## Rules

1. Never name a real or sample company in the engine.
2. Never report who did something. Report how many times it happened.
3. In clause patterns, avoid `[^.]` where an amount may appear. "£1.1 million" contains a dot.
4. Severity: `high` can stop or reprice the deal, `medium` needs checking or negotiating, `low` is good to know, `info` is shown in the document but is not a finding.
5. Mask first. If a new column type can identify a person, add it to `PERSONAL` before anything else.

## Example: a non-solicitation clause

```python
("Non-solicitation", r"non-solicit|shall not (solicit|entice)", "medium",
 "The buyer may not be free to hire or approach certain people or customers.", "Who is covered, and for how long after completion?"),
```

## Check

1. Add a small file that contains the new thing, and one that nearly does but should not match.
2. Add both to `tests/test_engine.py`.
3. Run the tests. The ACME results must not change unless you meant them to.

```sh
docker build -q --target dev -t bp-dev . && docker run --rm bp-dev
```
