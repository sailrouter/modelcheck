# AGENTS.md

Guide for coding agents working on Model check. `README.md` explains what
the page does, its architecture and its settings in full; this file holds
what an agent needs on top: commands, rules and the traps of this project.

## What it is

Model check compares saved forecasts of about 25 weather and wave models
with measurements at coastal stations and buoys (METAR, NDBC, Copernicus
Marine). One process serves everything: FastAPI (`backend/`) with the
collector in a thread beside it, and the built Vue 3 page
(`frontend/dist`). Data lives in SQLite under `var/`. The page answers at
the site's root, the API under `/api` (production: https://models.sailrouter.ai
behind nginx). The prefix is `URL_PREFIX` in config.py and `BASE` in
vite.config.ts; change both together.

## Layout

```
backend/src/modelcheck/
  api/        app.py (security headers, error bodies), routes.py, models.py (Pydantic), spa.py
  service/    stations.py, comparison.py, intelligence.py, ratelimit.py, errors.py
  collect/    collector.py (worker thread), progress.py, sources/ (metar, ndbc, copernicus, open_meteo, hourly, web)
  llm/        chat.py: SR.Intelligence (OpenAI) with fixed prompts and the daily token budget
  engine/     catalogue.py (stations, models, regions), variables.py, scoring.py, stats.py, model_info.py
  storage/    store.py (SQLite)
  config.py   every tunable value of the backend
backend/tests/   pytest, one file per module; helpers.py has StoreTestCase (fresh DB, fresh rate limits)
backend/tools/   build_stations.py, export_openapi.py
backend/data/    stations_world.json (built offline, versioned)
frontend/src/
  api/          client.ts (typed calls), schema.ts (GENERATED, never edit by hand)
  composables/  shared state (module-level refs); no store library
  components/   Vue components; charts/ are SVG components
  utils/        plain functions; tests beside them as *.test.ts (vitest)
  locales/      en, de, fr, it, es (same keys in all five)
  config.ts     every tunable value of the page
```

Each backend layer imports only from the layers below it
(api → service → collect/llm → engine → storage).

## Commands

Run from the repository root, with absolute paths where possible:

```bash
npm test          # pytest (backend) + vitest (frontend); no test needs the network
npm run lint      # ruff, pyright, vue-tsc
npm run build     # the page into frontend/dist
npm run types     # regenerate frontend/src/api/schema.ts after a change to api/models.py or routes.py
```

Single suites: `uv run --project backend pytest -q backend/tests/test_api.py`,
`npm --prefix frontend test`, `npm --prefix frontend run typecheck`.

A change is done when `npm test`, `npm run lint` and `npm run build` pass.

## Never do without an explicit request from the user

- **No git commands** unless asked. Show the full commit message before
  committing. No AI attribution in commits. **Never `git push`**: the user
  pushes.
- **No deployment** of any kind (rsync, scp, deploy scripts, restarting
  services on the server, migrations). Finishing a change locally is not a
  request to deploy it.
- **Do not start, stop or restart the dev or production servers.** The
  user runs `npm run dev` / `npm start` and restarts them after Python
  changes. Tell the user when a restart is needed.
- Root steps on a server (systemd, nginx, certbot, apt): prepare the files
  and give exact `sudo vi …` instructions; never work around root.

## Coding rules

These are enforced in review; break none of them.

- **No nested functions.** Every function at module or class level.
  Exception: Vue composables (`use*`), `install*` helpers and `<script
  setup>` may close over reactive state. Prefer module-level helpers even
  there: composable state is module-level, so most logic can live outside
  the `use*` function.
- **At most 40 lines per function**, composables and test functions
  included. Split into named helpers.
- **No hardcoded values.** Numbers, strings, URLs, keys, timings, sizes go
  into `backend/src/modelcheck/config.py` or `frontend/src/config.ts`, each
  with a comment saying what it is for. Accepted as data, not config:
  the catalogues in `engine/catalogue.py`, column layouts and codes of a
  source format inside its `sources/*.py`, and plain geometry (180, 360).
- **No dead code.** Remove what is unused, including needless `export`s.
  `knip --directory frontend` and `vulture` help find it.
- **No over-engineering.** Build what is needed now.
- Short docstrings/comments that say *why*; match the plain style of the
  existing code.

## Texts and languages

- Every visible text goes through vue-i18n and exists in all five
  locales: en, de, fr, it, es. Change all five together.
  `backend/tests/test_locales.py` fails on missing keys, differing
  placeholders, or a server error code without a text.
- A new error code the server sends (`service/errors.py`, chat codes) needs
  a text in the locales and a matching constant in `frontend/src/config.ts`.
- German texts never address the reader (no "Sie", "du"): write
  impersonally ("lässt sich", "wird").
- No em dashes anywhere in texts.
- Brand names (`PRODUCT`, `SAILROUTER_HOST`, `PUBLISHER`) come from
  `config.ts`, never literals in templates.
- SR.Intelligence output is labelled "Powered by SR.Intelligence".

## Security rules

- The page is public: no password, no accounts. Treat every request as
  coming from an anonymous stranger on the internet. Every answer carries
  `config.SECURITY_HEADERS`.
- Requests that cost money upstream are rate limited per client
  (`service/ratelimit.py`): SR.Intelligence calls, station loads and
  grid-cell fetches (`OPEN_RATE_*`). New paid calls need a limit too, and
  anything that grows with use needs a cap (like `TRACKED_MAX`).
- Never add an endpoint that changes shared state beyond what a viewer
  needs (tracking a station they open), and never expose server internals.
- The client address comes from `X-Real-IP` only when the request arrives
  from loopback (nginx). Do not trust other forwarded headers.
- Request bodies: `limit_body` refuses large and chunked bodies; use it on
  every POST.
- No page text ever reaches the LLM: prompts are fixed in `llm/chat.py`,
  the page only names the selection.
- LLM answers are rendered as elements (`RichText.vue`), never with
  `v-html`.
- Never log URLs with their query string (`web.without_query`): the
  Open-Meteo key travels there. Never print or log secrets.
- Secrets live in `.env` (gitignored, mode 600); nothing secret in the
  repo, its history or test fixtures.

## Traps

- `frontend/src/api/schema.ts` is generated: run `npm run types` after any
  API change and commit it with the change.
- Composable state is module-level and shared between tests:
  `App.test.ts` mounts one page for all its steps; backend tests reset the
  DB and the rate limiter through `StoreTestCase`.
- Only times at least one hour in the past may be returned (WeatherNext 3
  terms).
- The dev servers keep running old Python code until the user restarts
  them; the browser panel shares the user's localStorage (restore settings
  you change while testing).
- Shell: no `cd`, no inline `python -c`/heredocs that touch files; write
  throwaway scripts to `/tmp/opencode/` and run them as files; edit with the
  edit/write tools.
