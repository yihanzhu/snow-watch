"""Starts Snow Watch: python3 -m snow_watch --settings FILE

Exit 0 means that the run is good. In each other case the last line starts with
"::error::", which GitHub shows at the top of the run, and says why.
"""

import argparse
import os
import sys
import traceback
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

from snow_watch import Stop
from snow_watch.alerts import send_alert
from snow_watch.issues import Issues
from snow_watch.mode import read_mode
from snow_watch.page import update_page
from snow_watch.resorts import Resort
from snow_watch.settings import read_settings
from snow_watch.snow import Hour, Outlook, work_out
from snow_watch.weather import read_forecasts


class Arguments(argparse.ArgumentParser):
    def error(self, message):  # The normal one ends the program without an "::error::" line.
        raise Stop(f"wrong arguments: {message}")


def log_forecasts(resort: Resort, forecasts: dict[str, list[Hour]], outlook: Outlook) -> None:
    """Prints each number that the result comes from, so that a person can work it out again."""
    print(f"\n{resort.name}, {resort.middle_m} m, local time. Water in mm and temperature in °C of {', '.join(forecasts)}:")
    for hours in zip(*forecasts.values()):
        start = (hours[0].end - timedelta(hours=1)).astimezone(resort.zone)
        end = hours[0].end.astimezone(resort.zone)
        print(f"{start:%Y-%m-%d %H:%M} to {end:%H:%M} | "
              + " | ".join(f"{hour.water_mm:5} {hour.temperature_c:5}" for hour in hours))
    print(f"{resort.name}: {outlook.average_cm} cm of snow, {outlook.lowest_cm} to {outlook.highest_cm} cm, "
          f"best day {outlook.best_day}, {outlook.rain_mm} mm of rain")


def run(args: list[str], environment: Mapping[str, str]) -> None:
    parser = Arguments(prog="snow_watch")
    parser.add_argument("--settings", required=True, metavar="FILE")
    settings = read_settings(parser.parse_args(args).settings)
    mode = read_mode(environment)
    issues = Issues(environment)
    alert_cm = mode.alert_cm or settings.alert_cm
    # The log of a run is as private as the repository that holds the settings.
    names = ", ".join(resort.name for resort in settings.resorts)
    print(f"Follows {names}. The alert amount is {alert_cm} cm.")

    forecasts = read_forecasts(mode.weather_url, settings.resorts, datetime.now(timezone.utc))
    rows = [(resort, work_out(forecasts[resort.name], resort.zone)) for resort in settings.resorts]
    for resort, outlook in rows:
        log_forecasts(resort, forecasts[resort.name], outlook)

    # The waits for a forecast can pass midnight, and the quiet days count from the day of the alert.
    now = datetime.now(timezone.utc)
    known = issues.all()
    problems = []
    try:
        send_alert(issues, known, mode, rows, alert_cm, now)
    except Stop as error:  # The page must be new also when the alert fails.
        problems.append(str(error))
    try:
        update_page(issues, known, mode, rows, now)
    except Stop as error:
        problems.append(str(error))
    if problems:
        raise Stop("; and ".join(problems))


def main(args: list[str], environment: Mapping[str, str]) -> int:
    try:
        run(args, environment)
        return 0
    except Stop as error:
        reason = str(error)
    except Exception as error:  # Also a fault in the program must end with a reason.
        traceback.print_exc()
        reason = f"the program has a fault: {type(error).__name__}: {error}"
    # GitHub reads one line, and the log can mix the two outputs when one is still full.
    sys.stderr.flush()
    print("::error::" + " ".join(reason.split()), flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
