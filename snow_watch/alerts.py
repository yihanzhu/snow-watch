"""The alerts. Each one is an issue, and the last one is the memory that keeps the next quiet."""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from snow_watch import Stop
from snow_watch.issues import Issues
from snow_watch.mode import Mode
from snow_watch.page import TORONTO, Row, day_text, most_snow_first, report_text

QUIET_DAYS = 2  # After the day of the alert.
MUCH_MORE_CM = 10


@dataclass(frozen=True)
class Alert:
    time: datetime
    highest_cm: float


def last_alert(known: list[dict], mode: Mode) -> Alert | None:
    """Finds the newest alert of this run's kind in all issues, open and closed.

    An alert that cannot be read stops the run. Without it, the next alert could come twice,
    and nobody would see why.
    """
    start = mode.mark + "alert "
    found = []
    for issue in known:
        body = issue["body"] or ""
        if body.startswith(start + "{"):
            try:
                data, _ = json.JSONDecoder().raw_decode(body, len(start))
                alert = Alert(datetime.fromisoformat(data["time"]),
                              max(float(average) for average in data["averages"].values()))
                if alert.time.tzinfo is None:
                    raise ValueError("a time without a zone")
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                raise Stop(f"cannot read the first line of the alert in issue {issue['number']}") from error
            found.append(alert)
    return max(found, key=lambda alert: alert.time, default=None)


def is_quiet(last: Alert | None, highest_cm: float, now: datetime) -> bool:
    """Says if the last alert still counts. Its day and the next two are days in Toronto."""
    if last is None:
        return False
    days = (now.astimezone(TORONTO).date() - last.time.astimezone(TORONTO).date()).days
    # Both averages have one decimal. The difference of two such numbers can be 9.999999999999998.
    return days <= QUIET_DAYS and round(highest_cm - last.highest_cm, 1) < MUCH_MORE_CM


def send_alert(issues: Issues, known: list[dict], mode: Mode, rows: Sequence[Row], alert_cm: float,
               now: datetime) -> None:
    """Makes an alert when a resort reaches the amount and no earlier alert keeps this one quiet."""
    reached = most_snow_first([row for row in rows if row[1].average_cm >= alert_cm])
    if not reached:
        print(f"No alert: no resort reaches {alert_cm} cm.")
        return
    top, outlook = reached[0]
    last = last_alert(known, mode)
    if is_quiet(last, outlook.average_cm, now):
        print(f"No alert: the one of {last.time.astimezone(TORONTO):%Y-%m-%d %H:%M} named {last.highest_cm} cm.")
        return
    memory = json.dumps({"averages": {resort.name: found.average_cm for resort, found in reached},
                         "time": now.isoformat(timespec="seconds")})
    title = mode.title(f"{top.name}: {outlook.average_cm:.1f} cm of new snow, most on {day_text(outlook.best_day)}")
    issue = issues.create(title, f"{mode.mark}alert {memory} -->\n{report_text(reached, now)}", for_owner=True)
    print(f"The alert is issue {issue['number']}.")
