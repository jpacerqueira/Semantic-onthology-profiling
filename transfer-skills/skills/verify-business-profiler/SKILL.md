---
name: verify-business-profiler
description: Tests the Business Profiler, checks the running containers against real KiroGraph, and retakes the README screenshots. Use after any change to the engine, pack, bridge or UI, and before committing.
---

# Verify the Business Profiler

Run from the repository root.

## 1. Tests

```sh
docker build -q --target dev -t bp-dev . && docker run --rm bp-dev
```

They cover every planted issue, figures recalculated from the raw files, metric SQL, personal data in the export, a second business, bad files and unsafe names. They do **not** cover the UI, the bridge or KiroGraph itself. Steps 2 and 3 do.

## 2. The running app

```sh
docker compose up --build -d --wait
```

Open <http://localhost:8080>, load the sample deal and profile it. Then run the check inside the app container:

```sh
docker compose exec -T app python - < transfer-skills/skills/verify-business-profiler/scripts/check_live.py
```

It asks KiroGraph real questions, runs each metric's SQL on the real database, and exits with an error if anything is wrong. It checks the newest matter. To check another, add `-e MATTER=<slug>` before `app`.

## 3. Screenshots

Needs Node and Google Chrome on this machine.

```sh
npm install --prefix /tmp/shots playwright-core
cp transfer-skills/skills/verify-business-profiler/scripts/capture.mjs /tmp/shots/
node /tmp/shots/capture.mjs docs/images project-anvil
```

It takes the eight README pictures and fails on any browser error. **Look at every picture before committing.** A script cannot see overlapping labels.

If the profile is older than the code, choose **Profile again** first, or the pictures show old results.

## 4. After a rename or text change

Text search does not see everything. Also check inside the PDF and Word samples, the live `model.json` and `kirograph.db`, and the pictures.

## Traps

- `docker compose down -v` deletes every matter. Plain `down` keeps them.
- Rebuilding the image does not profile a matter again.
- Do not pipe a long run into `head`. It stops the run.
