"""Says if a run is real or a trial, from the environment that the workflow sets."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from snow_watch import Stop
from snow_watch.settings import check_amount

OPEN_METEO = "https://api.open-meteo.com"


@dataclass(frozen=True)
class Mode:
    trial: str = ""  # Empty in a real run.
    alert_cm: float | None = None  # None: the amount of the settings file counts.
    weather_url: str = OPEN_METEO

    @property
    def mark(self) -> str:
        """The start of the text of each issue that this run may read or change.

        "page -->" or "alert {" follows it. The space at its end keeps the trial "a" away from
        the trial "ab", and "trial" keeps each trial away from the real issues.
        """
        return f"<!-- snow-watch trial {self.trial} " if self.trial else "<!-- snow-watch "

    def title(self, text: str) -> str:
        return f"[trial {self.trial}] {text}" if self.trial else text


def read_mode(environment: Mapping[str, str]) -> Mode:
    """An empty variable is the same as none: the workflow always sets all of them."""
    kind = environment.get("SNOW_MODE", "")
    trial = environment.get("SNOW_TRIAL", "")
    amount = environment.get("SNOW_AMOUNT", "")
    url = environment.get("SNOW_WEATHER_URL", "")
    if kind == "live":
        # A real run with a part of a trial is a trial that lost its name. It must not write
        # to the real issues.
        if trial or amount or url:
            raise Stop("a live run takes no SNOW_TRIAL, SNOW_AMOUNT or SNOW_WEATHER_URL")
        return Mode()
    if kind != "trial":
        raise Stop(f'SNOW_MODE must be "live" or "trial", not "{kind}"')
    if not re.fullmatch("[a-z0-9-]+", trial):
        raise Stop(f'SNOW_TRIAL must be a name with only a-z, 0-9 and -, not "{trial}"')
    return Mode(trial, read_amount(amount) if amount else None, url.rstrip("/") or OPEN_METEO)


def read_amount(text: str) -> float:
    try:
        number = float(text)
    except ValueError:
        raise Stop(f'SNOW_AMOUNT must be a number of centimetres, not "{text}"') from None
    return check_amount(number, "SNOW_AMOUNT")
