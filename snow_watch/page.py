"""The page "Snow now", and the table that it shares with the alerts."""

from collections.abc import Sequence
from datetime import date, datetime
from zoneinfo import ZoneInfo

from snow_watch.issues import Issues
from snow_watch.mode import Mode
from snow_watch.resorts import Resort
from snow_watch.snow import Outlook

TORONTO = ZoneInfo("America/Toronto")
TITLE = "Snow now"

Row = tuple[Resort, Outlook]


def most_snow_first(rows: Sequence[Row]) -> list[Row]:
    return sorted(rows, key=lambda row: -row[1].average_cm)


def day_text(day: date | None) -> str:
    return f"{day:%A, %B} {day.day}" if day else "none"


def report_text(rows: Sequence[Row], now: datetime) -> str:
    """The table, the time and the source. `rows` has the order that the reader sees."""
    lines = ["| Resort | New snow | Lowest to highest | Best day | Rain |", "| --- | ---: | ---: | --- | ---: |"]
    for resort, outlook in rows:
        lines.append(f"| [{resort.name}]({resort.report_url}) | {outlook.average_cm:.1f} cm "
                     f"| {outlook.lowest_cm:.1f} to {outlook.highest_cm:.1f} cm "
                     f"| {day_text(outlook.best_day)} | {outlook.rain_mm:.1f} mm |")
    local = now.astimezone(TORONTO)
    return "\n".join([
        f"Updated {day_text(local.date())}, {local.year}, at {local:%H:%M} Toronto time.", "", *lines, "",
        "All numbers are forecasts for the 72 hours after the update, for halfway up each resort. They can be "
        "wrong. New snow, best day and rain are the average of three forecasts: GFS from the USA, GEM from Canada "
        "and ECMWF from Europe. Lowest to highest is the snow of the forecast with the least and of the one with "
        "the most. "
        "Each name links to the snow report of the resort.", "",
        "[Weather data by Open-Meteo.com](https://open-meteo.com/)"])


def update_page(issues: Issues, known: list[dict], mode: Mode, rows: Sequence[Row], now: datetime) -> None:
    """Writes the page of this run. `known` holds all issues, the oldest first.

    A real page is also pinned. A page of a trial is not, because GitHub pins at most three.
    """
    mark = mode.mark + "page -->"
    text = f"{mark}\n{report_text(most_snow_first(rows), now)}"
    title = mode.title(TITLE)
    page = next((issue for issue in known if (issue["body"] or "").startswith(mark)), None)
    if page:
        issues.rewrite(page["number"], title, text)
    else:
        page = issues.create(title, text)
    print(f"The page is issue {page['number']}.")
    if not mode.trial:
        issues.pin(page["node_id"])
