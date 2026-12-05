# Model check

How close did each weather model come to what was really measured? Model
check compares saved forecasts of about 25 weather and wave models with
measurements at coastal stations and buoys worldwide: wind, gusts, air
pressure, air and dew-point temperature, wave height, wave period, wave
direction and water temperature. It is built for sailors: stations stand
at sea or within 2 km of the coast, and wind is brought to 10 m with each
station's own anemometer height.

Two views:

- **Easy:** the main numbers in plain words, ranked by error.
- **Scientific:** 95 % confidence intervals corrected for autocorrelation,
  ranks shared by models that do not differ significantly (paired
  Diebold-Mariano test), RMSE, correlation, skill against persistence,
  error over lead time, scatter, daily cycle, Taylor diagram, a method
  box, CSV export and shareable links.

The page is in English, German, French, Italian and Spanish.

## Requirements

- Python 3.11 or newer. The server uses the standard library only.
- Optional: an OpenAI API key for the explanations of the local situation.
- Only to rebuild the station list: [uv](https://docs.astral.sh/uv/) (or
  Shapely and pyshp) and the GSHHG coastline.

## Run

```bash
python3 set_password.py   # once: username and password for the page
python3 server.py         # then open the address it prints
```

With npm the same is `npm run set-password` and `npm run dev`
(`npm test` runs the tests); npm only starts Python, no packages are
installed.

The page answers under `http://127.0.0.1:8780/modelcheck/`. The collector
runs in the same process: tracked stations get new measurements every
30 min and new forecasts every 3 h. A station opened for the first time is
tracked from then on, and its last week is loaded at once.

Everything the server writes goes to `data/` (SQLite database, password
hash, log). It is not versioned.

## Settings

All tunable values are in `config.py`. Environment variables:

| Variable | Default | Meaning |
| --- | --- | --- |
| `MODELCHECK_DATA_DIR` | `./data` | Database, password file, log, key file |
| `MODELCHECK_HOST` | `127.0.0.1` | Listen address |
| `MODELCHECK_PORT` | `8780` | Listen port |
| `MODELCHECK_URL_PREFIX` | `/modelcheck` | Path the page answers under |
| `OPENAI_API_KEY` | (none) | Key for the explanations; else `data/openai_key` (one line) |
| `MODELCHECK_CHAT_MODEL` | `gpt-5.5` | OpenAI model for the explanations |
| `MODELCHECK_LLM_DAILY_TOKENS` | `1500000` | Daily token budget for the explanations |
| `OPEN_METEO_API_KEY` | (none) | Open-Meteo subscription key; empty = free tier |

Without an OpenAI key the explanation button stays off; everything else
works.

Behind a reverse proxy, pass the prefix through unchanged, e.g. nginx:

```nginx
location /modelcheck/ {
    proxy_pass http://127.0.0.1:8780;
    # The rate limits count per client; trusted only from 127.0.0.1.
    proxy_set_header X-Real-IP $remote_addr;
}
```

## Tests

```bash
python3 -m unittest test_modelcheck
```

No network is needed.

## The station list

`stations_world.json` is built offline by `build_stations.py` and is
versioned. Rebuild it now and then; station lists change slowly.

1. Download the GSHHG shapefiles from
   <https://www.soest.hawaii.edu/pwessel/gshhg/> (`gshhg-shp-*.zip`) and
   unpack them.
2. Run:

```bash
uv run --with shapely --with pyshp python build_stations.py \
    path/to/GSHHS_shp/h/GSHHS_h_L1.shp
```

The path can also be given in `MODELCHECK_GSHHG`.

## Data sources and licences

| Source | Used for | Terms |
| --- | --- | --- |
| [aviationweather.gov](https://aviationweather.gov/) (NOAA) | METAR reports of airports | US public domain |
| [NDBC](https://www.ndbc.noaa.gov/) (NOAA) | Buoys and coastal stations | US public domain |
| [Open-Meteo](https://open-meteo.com/) | Forecasts, previous runs, marine models | Data CC BY 4.0; free tier for non-commercial use |
| WeatherNext 3 (Google) | AI ensemble forecast | Google's terms; only times at least 1 h old are shown |
| [GSHHG](https://www.soest.hawaii.edu/pwessel/gshhg/) | Coastline for the station list | LGPL |
| [Leaflet](https://leafletjs.com/) 1.9.4 (in `static/vendor/`) | Map | BSD-2-Clause |
| OpenStreetMap tiles | Map background | ODbL, © OpenStreetMap contributors |

This is not a navigation forecast. For safety decisions use official
forecasts and warnings.

## Licence

The code is under the MIT licence (`LICENSE`). The data sources above keep
their own terms. The SailRouter name and logo are not covered by the code
licence.
