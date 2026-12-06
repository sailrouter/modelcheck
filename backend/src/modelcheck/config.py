"""Settings for the Model check service.

Every tunable value lives here. Environment variables (MODELCHECK_*)
override the paths, the listen address and the port, so the same code runs
on a laptop and on a server under systemd without edits. Secrets and
per-machine values come from the .env file in the repository root.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# --- Where things live -------------------------------------------------

# backend/src/modelcheck/config.py -> the repository root, three levels up.
REPO_ROOT = Path(__file__).resolve().parents[3]
# Secrets and per-machine settings (gitignored, owner-readable only). Read
# before anything below; a variable already set in the environment wins.
# MODELCHECK_ENV_FILE points elsewhere (the tests point it at nothing).
ENV_FILE = Path(os.environ.get("MODELCHECK_ENV_FILE", str(REPO_ROOT / ".env")))
load_dotenv(ENV_FILE)
BACKEND_DIR = REPO_ROOT / "backend"
# Runtime data: SQLite database, password file, log. The whole
# folder is gitignored and never deployed.
DATA_DIR = Path(os.environ.get("MODELCHECK_DATA_DIR", str(REPO_ROOT / "var")))
DB_FILE = DATA_DIR / "modelcheck.db"
# How long a database call waits for another one's write lock (the
# collector thread and the web requests share the file).
DB_TIMEOUT_S = 30.0
AUTH_FILE = DATA_DIR / "auth.json"
LOG_FILE = DATA_DIR / "modelcheck.log"
# The built single-page app the server hands out (npm run build). In
# development Vite serves it instead and proxies the API to this server.
FRONTEND_DIR = Path(os.environ.get("MODELCHECK_FRONTEND_DIR", str(REPO_ROOT / "frontend" / "dist")))
# The page's language files, read by the tests that check every code has a text.
LOCALES_DIR = REPO_ROOT / "frontend" / "src" / "locales"
# Worldwide station list, built offline by tools/build_stations.py (tracked in git).
STATIONS_FILE = BACKEND_DIR / "data" / "stations_world.json"

# --- HTTP ----------------------------------------------------------------

LISTEN_HOST = os.environ.get("MODELCHECK_HOST", "127.0.0.1")
LISTEN_PORT = int(os.environ.get("MODELCHECK_PORT", "8780"))
# Path prefix the page and its API answer under (a reverse proxy passes
# e.g. example.org/modelcheck/ through unchanged).
URL_PREFIX = os.environ.get("MODELCHECK_URL_PREFIX", "/modelcheck")
# Behind nginx every request comes from this machine; the visitor's address
# (for the chat's rate limit) is in this header, trusted only from these peers.
FORWARDED_IP_HEADER = "X-Real-IP"
TRUSTED_PROXIES = frozenset({"127.0.0.1", "::1"})
# Realm shown in the browser's password prompt.
AUTH_REALM = "SailRouter Model check"
# Command-line flag of `python -m modelcheck` that skips the password, for
# `npm run dev`. Refused unless the server listens on one of these addresses.
DEV_FLAG = "--dev"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})

# --- Languages -------------------------------------------------------------
# SailRouter's five languages. The page texts live in frontend/src/locales/<code>.json;
# SR.Intelligence writes station descriptions and chat answers in the page's
# language, named to it as below. English is the fallback everywhere.
LANGUAGES: dict[str, str] = {
    "en": "English", "de": "German", "fr": "French", "it": "Italian", "es": "Spanish",
}
DEFAULT_LANGUAGE = "en"
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 3

# --- Password hashing (PBKDF2-SHA256) ------------------------------------

PBKDF2_ITERATIONS = 300_000
PBKDF2_SALT_BYTES = 16
# tools/set_password.py refuses shorter passwords. Basic auth has no lockout
# after failed tries, so the length is the main defence against guessing.
PASSWORD_MIN_CHARS = 12
# The password file and other secrets are written readable by their owner only.
SECRET_FILE_MODE = 0o600
# Verified Authorization headers are remembered (as SHA-256) so a page
# load does not pay for PBKDF2 on every request. Capped, cleared on restart.
AUTH_CACHE_MAX = 32

# --- Data sources ----------------------------------------------------------

METAR_URL = "https://aviationweather.gov/api/data/metar"
# aviationweather.gov keeps about 7 days; the backfill asks for all of it,
# one station per request (an answer stops at 400 reports).
METAR_BACKFILL_HOURS = 168
# NOAA NDBC buoys: the realtime text file of one station (about 45 days,
# every 10-30 min). Speeds in m/s, "MM" for a missing value. Public domain.
NDBC_URL = "https://www.ndbc.noaa.gov/data/realtime2/{station}.txt"
# Station page with "Site elevation" and "Anemometer height", read once
# when an NDBC station is first tracked.
NDBC_STATION_PAGE_URL = "https://www.ndbc.noaa.gov/station_page.php?station={station}"
NDBC_MISSING = "MM"
MS_TO_KN = 1.943844
# Wind is compared at the models' 10 m. A buoy anemometer sits about 4 m
# above the sea; its wind is raised to 10 m with the neutral log profile
# u(10)/u(h) = ln(10/z0)/ln(h/z0), z0 = roughness length of open sea.
TARGET_HEIGHT_M = 10.0
SEA_ROUGHNESS_M = 0.0002
# Mean earth radius for great-circle distances (station to model grid cell).
EARTH_RADIUS_KM = 6371.0
# METAR wind is measured at the standard 10 m.
METAR_ANEMOMETER_HEIGHT_M = 10.0
# Copernicus Marine In Situ TAC, global near-real-time product: one NetCDF
# file per platform and UTC day, public over HTTPS (no login needed for the
# files). {stem} is the platform's file stem from the catalogue, e.g.
# GL_TS_MO_6100218; {day} is YYYYMMDD. Data: E.U. Copernicus Marine Service.
COPERNICUS_FILE_URL = (
    "https://s3.waw3-1.cloudferro.com/mdl-native-01/native/INSITU_GLO_PHYBGCWAV_DISCRETE_MYNRT_013_030/"
    "cmems_obs-ins_glo_phybgcwav_mynrt_na_irr_202311/latest/{day}/{stem}_{day}.nc"
)
# Times in the files: days since this moment (checked against the file's units).
COPERNICUS_TIME_UNITS = "days since 1950-01-01T00:00:00Z"
COPERNICUS_EPOCH_S = -631152000  # 1950-01-01T00:00:00Z as UNIX seconds
# Quality flags taken: 1 good, 2 probably good (OceanSITES/Copernicus scale).
COPERNICUS_GOOD_QC = (1, 2)
# The files store single precision (1.28 reads 1.2799999...); values are
# rounded to this many decimals, wind directions to whole degrees.
COPERNICUS_DECIMALS = 3
# Copernicus platforms deliver hours to a day late (Spain about 3 h, Italy and
# France about a day, as probed 2026-12-05). A load always reads at least
# this far back, so data that arrived late since the last load is picked up,
# and a station only counts as having a hole when its newest measurement is
# older than COPERNICUS_DELAY_S.
COPERNICUS_RECENT_HOURS = 48
COPERNICUS_DELAY_S = 30 * 3600
# Open-Meteo subscription key (empty = free tier). With a key every
# Open-Meteo request goes to the customer host of the same endpoint.
OPEN_METEO_API_KEY = os.environ.get("OPEN_METEO_API_KEY", "").strip()
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ENSEMBLE_URL = "https://ensemble-api.open-meteo.com/v1/ensemble"
OPEN_METEO_PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
# Waves and sea temperature (the Marine API; Previous Runs serves its models too).
OPEN_METEO_MARINE_FORECAST_URL = "https://marine-api.open-meteo.com/v1/marine"
# Generic client name (no personal details in requests to outside services).
HTTP_USER_AGENT = "modelcheck/1.0"
HTTP_TIMEOUT_S = 30.0
# A request whose transfer breaks off (the server closed the connection
# mid-answer) or that meets a busy server is tried this many times in all,
# waiting HTTP_RETRY_PAUSE_S x the attempt number between tries.
HTTP_TRIES = 3
HTTP_RETRY_PAUSE_S = 5.0
HTTP_RETRY_STATUSES = (429, 502, 503, 504)
# A Previous Runs request carries every model x lead day x quantity (several
# hundred series) and can take longer than an ordinary request.
PREVIOUS_RUNS_TIMEOUT_S = 120.0

# --- Collection schedule -------------------------------------------------

# The tracked stations' latest forecasts are saved this often. Measurements
# are not polled: they are loaded when a station is opened (below).
FORECAST_INTERVAL_S = 3 * 60 * 60
# After a start, an overdue forecast turn waits this long (the server is not
# busy loading the moment it comes up).
FIRST_FORECAST_DELAY_S = 30 * 60
# Opening a tracked station loads what is missing (with the progress card):
# a hole of more than CATCHUP_OBS_GAP_S between stored measurements (or up
# to now) since its last load, or no forecast saved for CATCHUP_FORECAST_GAP_S.
# Nothing is loaded at a restart; the forecast turn carries on from the database.
CATCHUP_OBS_GAP_S = 2 * 60 * 60
# A station whose load finds no measurement in the whole past week is
# "silent": untracked and hidden from map and search for SILENT_DAYS, then
# offered again (seasonal airports reopen).
SILENT_DAYS = 30
CATCHUP_FORECAST_GAP_S = FORECAST_INTERVAL_S + 60 * 60
# Only "tracked" stations are collected continuously: a station becomes
# tracked when someone opens it (its last week is loaded at once), and is
# dropped after this long unseen, or when more than the limit are tracked
# (the one seen longest ago goes first). Sized for the free Open-Meteo tier.
TRACKED_MAX = 50
TRACKED_EXPIRY_DAYS = 14
# The settings pane lists the stations viewed last, by anyone (from the
# tracked stations' last_viewed), this many.
RECENT_COUNT = 10
# NDBC keeps 45 days for US stations but only the last 24 hours for many
# international ones (North Sea platforms). A tracked station whose stored
# record starts less than this long ago is flagged on the page: its
# scores appear once the Model check has collected enough hours itself.
SHORT_RECORD_S = 2 * 86400
# Lead days compared: day 0 (made 0-24 h ahead) to day 7 (168-192 h).
# Everything Open-Meteo's Previous Runs API offers.
LEAD_DAYS = 8
# How far ahead each saved forecast reaches; matches the longest lead bucket.
FORECAST_HORIZON_DAYS = LEAD_DAYS
# Previous Runs: the plain variable is the latest run before each hour
# (day 0); `*_previous_dayN` the run N days earlier. All of them fill the
# lead buckets for the past week on every start.
PREVIOUS_RUN_DAYS = tuple(range(LEAD_DAYS))
# Nominal lead of a day-N value: the middle of day N's bucket.
PREVIOUS_RUN_LEAD_OFFSET_H = 12
# Rows older than this are deleted, keeping the database small.
RETENTION_DAYS = 30

# --- Scoring -------------------------------------------------------------

# Lead-time buckets in hours, [start, end): one per lead day.
LEAD_BUCKETS_H = tuple((d * 24, (d + 1) * 24) for d in range(LEAD_DAYS))
# An observation counts for an hourly forecast if it lies this close to
# the full hour (METAR comes at :00 and :30; the :30 ones are skipped).
OBS_MATCH_TOLERANCE_S = 10 * 60
# Below this wind both directions are meaningless; no direction error.
DIRECTION_MIN_KN = 5.0
# Fewer observations than this in a cell: "not enough data", no number.
MIN_OBS_FOR_SCORE = 24
SCORE_WINDOW_DAYS_DEFAULT = 7
SCORE_WINDOW_DAYS_MAX = RETENTION_DAYS
# --- SR.Intelligence (OpenAI Chat Completions) ------------------------------

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
# The key comes from this environment variable (normally set in .env); it
# is never copied or logged. No key: explanations and descriptions are off.
OPENAI_KEY_ENV = "OPENAI_API_KEY"
CHAT_MODEL = os.environ.get("MODELCHECK_CHAT_MODEL", "gpt-5.5")
# gpt-5.5 counts its reasoning against this limit too, so it is set well
# above the length of the answer itself.
CHAT_MAX_TOKENS = 4000
# Against misuse and runaway cost (there is no free chat: the page can only
# ask for the local-situation explanation, whose text is fixed on the server):
# - per browser (client address), explanations and new station descriptions
#   are limited per minute and per hour (in memory; a restart clears them);
# - for the whole server, every OpenAI call's tokens are counted per UTC day
#   (in the database); once LLM_DAILY_TOKEN_BUDGET is used, SR.Intelligence
#   pauses until the next day. One explanation is about 8,000 tokens.
# The same explanation (station, quantity, period, lead time, language) is
# written once and served from memory for this long: the scores behind it
# change hourly, and asking again costs nothing.
EXPLAIN_CACHE_S = 60 * 60
# Opening a station costs upstream calls only when it loads data (a first
# open: dozens of Open-Meteo requests; a catch-up) or fetches its models'
# grid cells. Those are limited per client, against a script working
# through the station list and using up the Open-Meteo plan; opening a
# station that is up to date is never counted.
OPEN_RATE_PER_MINUTE = 10
OPEN_RATE_PER_HOUR = 60
# The rate limiter keeps the recent request times of this many (kind,
# client) pairs before it drops those with nothing left in their window.
RATELIMIT_MAX_CLIENTS = 10_000
EXPLAIN_RATE_PER_MINUTE = 3
EXPLAIN_RATE_PER_HOUR = 20
DESCRIBE_RATE_PER_HOUR = 20
LLM_DAILY_TOKEN_BUDGET = int(os.environ.get("MODELCHECK_LLM_DAILY_TOKENS", "1500000"))
# A station description is two or three sentences (plus the model's reasoning).
DESCRIBE_MAX_TOKENS = 2000
CHAT_TIMEOUT_S = 90.0
# Largest request body the server reads (the explain request is a few dozen bytes).
MAX_BODY_BYTES = 4 * 1024
# Scientific view (stats.py): 95 % confidence intervals, with the sample size
# shrunk for the correlation between neighbouring hours (lag-1, capped so a
# very smooth series still keeps some weight).
CI_Z = 1.96
AUTOCORR_MAX = 0.95
# Two models are only compared on hours both forecast, at least this many.
MIN_PAIRED_HOURS = 24
# Fewer values than this give no correlation and no autocorrelation.
MIN_SERIES_VALUES = 3
# Decimals of the numbers the API returns: errors and biases, ratios
# (correlation r, skill), and the chart's speeds and directions.
SCORE_DECIMALS = 2
RATIO_DECIMALS = 3
SERIES_DECIMALS = 1
# Below this both components of a mean direction vector are taken as zero:
# opposite directions cancel and there is no mean direction.
DIRECTION_EPSILON = 1e-9

# The time series handed to the model is thinned to at most this many
# points, so the brief stays small whatever the period.
CHAT_SERIES_MAX_POINTS = 80

# The page shows only times at least this far in the past. Required for
# WeatherNext 3 (Google's real-time terms cover anything newer than one
# hour), applied to every model for simplicity.
PUBLIC_DELAY_S = 60 * 60

# --- API ---------------------------------------------------------------------
# Confidence level of every interval on the page (named in the method box).
CI_PERCENT = 95
# Files of the single-page app whose names carry a content hash (Vite's
# assets/) may be cached for good; index.html never, so a new build shows at once.
ASSET_CACHE_CONTROL = "public, max-age=31536000, immutable"
NO_CACHE_CONTROL = "no-store"
# Sent with every answer: no MIME sniffing, no full URL in the Referer to
# other sites, never shown inside another site's frame (clickjacking), no
# camera, microphone or location. A full Content-Security-Policy belongs in
# nginx once tested against the built page (see the security review).
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
SPA_ASSETS_DIR = "assets"
SPA_INDEX = "index.html"
