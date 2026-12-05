"""Model check: how close each weather model came to a real station.

Layers, each importing only from the ones below it:

- `api`: FastAPI routes, password check, the single-page app
- `service`: what each answer holds (stations, comparison, SR.Intelligence)
- `collect`: the background collector and the data sources
- `llm`: SR.Intelligence's prompts and calls
- `engine`: catalogue, quantities, scoring and statistics
- `storage`: the SQLite store
- `config`: every tunable value
"""
