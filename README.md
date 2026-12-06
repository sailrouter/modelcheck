# Model check

How close did each weather model come to what was really measured? Model
check compares saved forecasts of about 25 weather and wave models with
measurements at coastal stations and buoys worldwide: wind, gusts, air
pressure, air and dew-point temperature, wave height, wave period, wave
direction and water temperature. It is built for sailors: stations stand
at sea or within 2 km of the coast, and wind is brought to 10 m with each
station's own anemometer height. Measurements come from airports (METAR),
NOAA's NDBC buoys and coastal stations, and moored buoys and platforms
worldwide from Copernicus Marine (green on the map).

**Part of SailRouter.** Model check belongs to the
[SailRouter](https://sailrouter.ai) project. It is there to understand
weather models better: which one to trust where, how fast each loses
accuracy, and where it goes wrong. That knowledge makes weather routing
better, because a route is only as good as the forecast it runs through.

**What the code is.** It compares public data, nothing more: it collects
published measurements and published model forecasts and puts them side
by side with standard statistics (mean errors, confidence intervals, a
paired significance test). There is no forecasting algorithm, no machine
learning and no routing in it; every number can be traced back to the
measurements and forecasts it came from.

**Author.** Written by Jürgen Schmidt, founder and developer of SailRouter
at anares.ai GmbH.

## The page

- **Top bar:** language and bright/dark.
- **Download progress:** a card over the page while the server loads a
  station's data (for a station opened the first time: its last week).
- **Settings pane** (left, collapsible): station search and the map of all
  stations (colour by kind, Copernicus Marine platforms in green), the
  period (3, 7, 14 or 30 days), the lead time (forecast made 0-24 h,
  24-48 h … ahead), easy or scientific view, and the 10 stations anyone
  viewed last. The address bar always holds a link to the same selection.
- **Station pane**, two tabs: *Station* (a map, the station's facts and a
  short description, and a big button that opens the second tab) and
  *Explain the local situation* (an explanation on request);
  both texts are written by SR.Intelligence. A click on the small map opens
  the large map centred on the station, which carries an orange halo.
- **Ranking list and chart:** one tab per quantity the station measures,
  every model's errors in the chosen lead time, and the measured values
  against each model's forecast, with a drag handle between them.
- **About page** (`/about`, linked from the footer): what the
  page does, data and credits, SailRouter, licence.

Two views:

- **Easy:** the main numbers in plain words, ranked by error.
- **Scientific:** 95 % confidence intervals corrected for autocorrelation,
  ranks shared by models that do not differ significantly (paired
  Diebold-Mariano test), RMSE, correlation, skill against persistence,
  four analysis charts (error over lead time, scatter, daily cycle, Taylor
  diagram) with hover, the method as an overlay, and CSV export.

The page is in English, German, French, Italian and Spanish.

## Architecture

One process serves everything: a FastAPI application with the collector
running beside it in a thread, and the built Vue page as static files.

```
 browser ──────HTTP──────────▶ api/        routes, security headers, the built page
                                  │
                                service/    what each answer holds
                                  │   ╲
                  collect/ ◀──────┤    llm/     SR.Intelligence (OpenAI)
  METAR, NDBC, Copernicus,        │
  Open-Meteo                      │
                                engine/     catalogue, scoring, statistics
                                  │
                                storage/    SQLite (var/modelcheck.db)
```

**Backend** (`backend/src/modelcheck/`), each layer importing only from the
ones below it:

| Layer | Holds |
| --- | --- |
| `api/` | `app.py` (security headers on every answer, error bodies, the collector in the lifespan), `routes.py` (the JSON API), `models.py` (Pydantic shapes of every answer), `spa.py` (the built page, `index.html` for every other path) |
| `service/` | `stations.py` (station list, one station, model grid cells, tracking), `comparison.py` (scores and series for a selection), `intelligence.py` (descriptions and explanations with cache and rate limits), `ratelimit.py` (per-client limits), `errors.py` (refusals with a code the page writes out) |
| `collect/` | `collector.py` (one worker thread: the tracked stations' forecasts every 3 h; a station's last week when it is first opened, and what it misses when it is opened again), `sources/` (`metar`, `ndbc`, `copernicus` (daily NetCDF files), `open_meteo`, `hourly` for what the buoy sources share, and `web` for the shared HTTP requests with retries) |
| `llm/` | `chat.py`: the fixed prompts, the facts handed to the model, the daily token budget |
| `engine/` | station and model catalogue, quantities, scoring, statistics (confidence intervals, shared ranks, skill) |
| `storage/` | `store.py`: the SQLite store |
| `config.py` | every tunable value, with environment variables for paths and ports |

The page is at the site's root (https://models.sailrouter.ai/), the API
answers under `/api`: `stations`, `station`, `describe`,
`model_cells`, `status`, `recent`, `track`, `scores`, `series`, `explain`. Its schema
is at `/api/openapi.json`. Only times at least one hour in the
past are ever returned (Google's terms for WeatherNext 3).

**Frontend** (`frontend/src/`): Vue 3 with TypeScript, Vite, Tailwind,
vue-i18n and MapLibre. State lives in composables, as in SailRouter's app,
not in a store library.

| Folder | Holds |
| --- | --- |
| `api/` | `client.ts` (typed calls), `schema.ts` (generated from the backend, never edited by hand) |
| `composables/` | shared state: the catalogue, the selection, the comparison's data, the collector status, the explanation, the page (comparison or about), the full map, theme, texts |
| `components/` | `AppHeader`, `SidePanel`, `StationHead`, `StationPane` (tabs `StationTab`, `ExplainTab`), `StationMap`, `MapFilter`, `RecentStations`, `MethodBox`, `RankingCard`, `ChartCard`, `AboutPage`, `ProgressOverlay` and small parts |
| `components/charts/` | the time series and the four analysis charts, each an SVG component with hover, sharing `SciFrame` and `ChartTooltip` |
| `utils/` | plain functions with vitest tests: statistics, scales, chart geometry, ranking, cell text, CSV, the address, the map's data |
| `locales/` | the page texts, one file per language, all with the same keys |
| `config.ts` | every tunable value of the page |

The map loads as its own file after the rest of the page; its web worker
(needed to draw the stations) is shipped as a file of its own and named to
MapLibre in `StationMap.vue`.

## Layout

```
backend/            Python package (FastAPI), tests and tools
  src/modelcheck/   api/, service/, collect/, llm/, engine/, storage/, config.py
  data/             the station list (built by tools/build_stations.py)
  tests/            pytest, one file per module
  tools/            build_stations.py, export_openapi.py
frontend/           Vue 3 single-page app
  src/              api/, components/, composables/, utils/, locales/, config.ts
  public/           logo and icon
  dist/             the built page (npm run build, not versioned)
scripts/            generate-api-types.sh
var/                runtime data: database, log (not versioned)
.env                secrets and per-machine settings (not versioned, see Settings)
package.json        npm run dev / build / start / test / lint / types
```

## Requirements

- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/)
- Node.js 22 or newer and npm
- Optional: an OpenAI API key for the explanations of the local situation

## Set up

```bash
npm install   # frontend packages, and the backend's environment (uv sync)
```

## Develop

```bash
npm run dev
```

This starts the API on `http://127.0.0.1:8780` and Vite on
`http://127.0.0.1:5190/`. Open the Vite address: the page reloads on
every change, and Vite passes `/api` to the backend.
After a change to Python code, stop with Ctrl+C and start again.

The collector runs inside the API process: tracked stations get their
newest forecasts saved every 3 h. Measurements are not polled; they are
loaded when a station is opened. A station opened for the first time is
tracked from then on and its last week is loaded at once; opened again, it
loads what is missing since its last load. Copernicus platforms deliver
hours to a day late, so each load reads at least their last two days.

## Run in production

```bash
npm run build   # the page into frontend/dist
npm start       # API and page on http://127.0.0.1:8780/
```

The server hands out what is in `frontend/dist`: a change to the page shows
only after the next `npm run build` (a reload is enough then; the server
need not restart). Files under `assets/` carry a content hash and are cached
for good, `index.html` never.

Behind a reverse proxy, pass every path through unchanged, e.g. nginx:

```nginx
location / {
    proxy_pass http://127.0.0.1:8780;
    # The rate limits count per client; trusted only from 127.0.0.1.
    proxy_set_header X-Real-IP $remote_addr;
}
```

### Protection built in

The page is public: no password, no accounts. What protects the server
and the paid services behind it:

- Every answer carries `nosniff`, a strict Referrer-Policy, a ban on being
  framed by other sites and a Permissions-Policy (`SECURITY_HEADERS` in
  `config.py`).
- Requests that cost money upstream are limited per client: explanations
  and descriptions (`EXPLAIN_RATE_*`, `DESCRIBE_RATE_*`, plus the daily
  token budget) and station loads and grid-cell fetches from Open-Meteo
  (`OPEN_RATE_*`; beyond them `/track` answers 429 and the page asks to
  wait a few minutes).
- At most `TRACKED_MAX` stations get their forecasts saved every 3 h; a
  station nobody opens for `TRACKED_EXPIRY_DAYS` drops out.
- Bodies larger than `MAX_BODY_BYTES` or of unstated length (chunked) are
  refused.

In production, nginx limits requests per address (`limit_req`) on top.

## Settings

All tunable values are in `backend/src/modelcheck/config.py` and
`frontend/src/config.ts`. Secrets and per-machine values go into `.env` in
the repository root (gitignored; `chmod 600 .env`), one `NAME=value` per
line. A variable already set in the environment wins over the file.
Environment variables:

| Variable | Default | Meaning |
| --- | --- | --- |
| `MODELCHECK_DATA_DIR` | `./var` | Database, log |
| `MODELCHECK_FRONTEND_DIR` | `./frontend/dist` | The built page the server hands out |
| `MODELCHECK_HOST` | `127.0.0.1` | Listen address |
| `MODELCHECK_PORT` | `8780` | Listen port |
| `MODELCHECK_URL_PREFIX` | (empty: the site's root) | Path the page answers under, e.g. `/modelcheck`; must match `BASE` in `frontend/vite.config.ts` |
| `MODELCHECK_ENV_FILE` | `./.env` | The file the variables below are read from |
| `OPENAI_API_KEY` | (none) | Key for the explanations |
| `MODELCHECK_CHAT_URL` | OpenAI's Chat Completions | Where the requests go; any server in OpenAI's format, e.g. a local Ollama (`http://<host>:11434/v1/chat/completions`) |
| `MODELCHECK_CHAT_MODEL` | `gpt-5.5` | OpenAI model for the explanations |
| `MODELCHECK_CHAT_REASONING_EFFORT` | (unset: the model's default) | How long the model thinks: `low`, `medium`, `high`; less is cheaper |
| `MODELCHECK_LLM_DAILY_TOKENS` | `1500000` | Daily token budget for the explanations |
| `OPEN_METEO_API_KEY` | (none) | Open-Meteo subscription key; empty = free tier |
| `COPERNICUSMARINE_SERVICE_USERNAME`, `COPERNICUSMARINE_SERVICE_PASSWORD` | (none) | Copernicus Marine account, read by the `copernicusmarine` toolbox; the service needs no login (the in situ files are public over HTTPS) |

Without an OpenAI key the explanation button stays off; everything else
works.

## Tests and checks

```bash
npm test        # pytest (backend) and vitest (frontend)
npm run lint    # ruff, pyright, vue-tsc
npm run types   # regenerate frontend/src/api/schema.ts after an API change
```

No test needs the network.

## The station list

`backend/data/stations_world.json` is built offline and is versioned.
Rebuild it now and then; station lists change slowly.

1. Download the GSHHG shapefiles from
   <https://www.soest.hawaii.edu/pwessel/gshhg/> (`gshhg-shp-*.zip`) and
   unpack them.
2. Run:

```bash
uv run --no-project --with shapely --with pyshp --with netcdf4 \
    python backend/tools/build_stations.py path/to/GSHHS_shp/h/GSHHS_h_L1.shp
```

The path can also be given in `MODELCHECK_GSHHG`. The run reads the
Copernicus index (about 40 MB) and the newest file of every moored platform
(for its name), so it takes several minutes. Platforms NDBC already serves
are left to NDBC.

## Data sources and licences

| Source | Used for | Terms |
| --- | --- | --- |
| [aviationweather.gov](https://aviationweather.gov/) (NOAA) | METAR reports of airports | US public domain |
| [NDBC](https://www.ndbc.noaa.gov/) (NOAA) | Buoys and coastal stations | US public domain |
| [Copernicus Marine Service](https://marine.copernicus.eu/) | Moored buoys and platforms worldwide (In Situ TAC, global near-real-time product) | Free with attribution: "Generated using E.U. Copernicus Marine Service Information" |
| [Open-Meteo](https://open-meteo.com/) | Forecasts, previous runs, marine models | Data CC BY 4.0; free tier for non-commercial use |
| WeatherNext 3 (Google) | AI ensemble forecast | Google's terms; only times at least 1 h old are shown |
| [GSHHG](https://www.soest.hawaii.edu/pwessel/gshhg/) | Coastline for the station list | LGPL |
| [MapLibre GL JS](https://maplibre.org/) | Map | BSD-3-Clause |
| OpenStreetMap tiles | Map background | ODbL, © OpenStreetMap contributors |
| [EOxCloudless 2016](https://cloudless.eox.at) (EOX IT Services GmbH) | Satellite background (switch on the map): cloud-free Sentinel-2 mosaic, about 10 m | CC BY 4.0, allowed as a basemap on commercial sites, credit with links required (later years are non-commercial only). Provider set in `frontend/src/config.ts` |

This is not a navigation forecast. For safety decisions use official
forecasts and warnings.

## Licence

The code is under the MIT licence (`LICENSE`), © 2026 anares.ai GmbH. The
data sources above keep their own terms. SailRouter is a product of
anares.ai GmbH; the SailRouter name and logo are not covered by the code
licence.
