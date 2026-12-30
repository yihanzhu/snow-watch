"""Reads the three weather forecasts from Open-Meteo."""

import math
import time
import urllib.parse
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from snow_watch import Stop
from snow_watch.resorts import Resort
from snow_watch.snow import Hour
from snow_watch.web import NoAnswer, ask

# "Seamless" means that Open-Meteo takes the finer short-range model of the same weather service
# for as long as it reaches, and then the global one: HRRR and then GFS for the USA, and HRDPS,
# RDPS and then GDPS for GEM (open-meteo.com/en/docs/gfs-api and /gem-api).
MODELS = {"GFS": "gfs_seamless", "GEM": "gem_seamless", "ECMWF": "ecmwf_ifs025"}
HOURS = 72
WAITS = (60, 300)  # Seconds before the second and the third try.

Forecasts = dict[str, dict[str, list[Hour]]]  # By the name of the resort, then of the model.


def window(start: datetime) -> list[datetime]:
    """The ends of the 72 hours, in UTC. The first one is the hour in which the run starts."""
    first = start.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return [first + timedelta(hours=n + 1) for n in range(HOURS)]


def address(base: str, resorts: Sequence[Resort], ends: list[datetime]) -> str:
    """One request for all resorts: many requests at once get the answer "too many"."""
    return f"{base}/v1/forecast?" + urllib.parse.urlencode({
        "latitude": ",".join(str(resort.latitude) for resort in resorts),
        "longitude": ",".join(str(resort.longitude) for resort in resorts),
        # The height decides the temperature, so it decides between snow and rain.
        "elevation": ",".join(str(resort.middle_m) for resort in resorts),
        "hourly": "precipitation,temperature_2m",
        "models": ",".join(MODELS.values()),
        "start_hour": f"{ends[0]:%Y-%m-%dT%H:%M}",
        "end_hour": f"{ends[-1]:%Y-%m-%dT%H:%M}",
        "timeformat": "unixtime",
        "timezone": "GMT",
    }, safe=",:")


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def read_hours(place: object, model: str, ends: list[datetime]) -> list[Hour] | None:
    """Reads one forecast for one resort, or gives None when it has a gap."""
    try:
        hourly = place["hourly"]
        rows = dict(zip(hourly["time"], zip(hourly[f"precipitation_{model}"], hourly[f"temperature_2m_{model}"])))
        values = [rows[int(end.timestamp())] for end in ends]
    except (KeyError, TypeError):
        return None
    if not all(is_number(water) and water >= 0 and is_number(temperature) for water, temperature in values):
        return None
    return [Hour(end, water, temperature) for end, (water, temperature) in zip(ends, values)]


def read_forecasts(base: str, resorts: Sequence[Resort], start: datetime) -> Forecasts:
    """Gives all three forecasts for each resort, or stops when one is still missing at the end.

    The resorts share the two waits, because the workflow ends a run after 20 minutes. A
    forecast that came complete stays: a later try fills only what is missing.
    """
    ends = window(start)
    found: Forecasts = {resort.name: {} for resort in resorts}
    problem = ""
    for seconds in (0, *WAITS):
        missing = [resort for resort in resorts if len(found[resort.name]) < len(MODELS)]
        if not missing:
            break
        if seconds:
            print(f"{problem}. Tries again in {seconds} seconds.", flush=True)
            time.sleep(seconds)
        try:
            places = ask("Open-Meteo", address(base, missing, ends))
        except NoAnswer as error:
            problem = str(error)
            continue
        if isinstance(places, dict):  # For one resort, the answer is no list.
            places = [places]
        if not isinstance(places, list) or len(places) != len(missing):
            problem = "Open-Meteo gave another number of places than the run asked for"
            continue
        for resort, place in zip(missing, places):  # Both have the same order.
            for name, model in MODELS.items():
                if name not in found[resort.name]:
                    hours = read_hours(place, model, ends)
                    if hours:
                        found[resort.name][name] = hours
        gaps = [f"{name} for {resort.name}" for resort in missing for name in MODELS if name not in found[resort.name]]
        problem = f"Open-Meteo has a gap in {', '.join(gaps)}" if gaps else ""
    if problem:
        raise Stop(f"cannot read all forecasts: {problem}")
    # The order of MODELS, also when a later try filled one of them.
    return {resort.name: {name: found[resort.name][name] for name in MODELS} for resort in resorts}
