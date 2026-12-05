"""Where measurements and forecasts come from.

- `metar`: airport reports (aviationweather.gov)
- `ndbc`: buoys and coastal stations (ndbc.noaa.gov)
- `open_meteo`: every model's forecasts, latest and past runs
- `web`: the HTTP requests they all share (with retries)
- `batch`: what one fetch hands to the store

Wind is asked for in knots, everything in UNIX time, so no unit or timezone
conversion happens anywhere else.
"""
