"""The alerts. Each one is an issue, and the last one is the memory that keeps the next quiet."""

import json
import math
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
    issue: dict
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
        if body.startswith(start):
            try:
                # The line must end with the mark, or an edit broke it.
                data = json.loads(body.partition("\n")[0].rstrip().removeprefix(start).removesuffix(" -->"))
                alert = Alert(issue, datetime.fromisoformat(data["time"]),
                              max(float(average) for average in data["averages"].values()))
                if alert.time.tzinfo is None or not math.isfinite(alert.highest_cm):
                    raise ValueError("a time without a zone, or no real number")
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                raise Stop(f"cannot read the first line of the alert in issue {issue['number']}") from error
            found.append(alert)
    return max(found, key=lambda alert: alert.time, default=None)


def is_quiet(last: Alert | None, now: datetime) -> bool:
    """Says if the last alert still counts. Its day and the next two are days in Toronto."""
    if last is None:
        return False
    return (now.astimezone(TORONTO).date() - last.time.astimezone(TORONTO).date()).days <= QUIET_DAYS


def send_alert(issues: Issues, known: list[dict], mode: Mode, rows: Sequence[Row], alert_cm: float,
               now: datetime) -> None:
    """Makes an alert when a resort reaches the amount and no earlier alert keeps this one quiet.

    When it makes none, it looks after the alert that still counts: a run can end after it made
    the issue and before the owner was assigned.
    """
    reached = most_snow_first([row for row in rows if row[1].average_cm >= alert_cm])
    last = last_alert(known, mode)
    quiet = is_quiet(last, now)
    # Both averages have one decimal. The difference of two such numbers can be 9.999999999999998.
    if reached and not (quiet and round(reached[0][1].average_cm - last.highest_cm, 1) < MUCH_MORE_CM):
        top, outlook = reached[0]
        memory = json.dumps({"averages": {resort.name: found.average_cm for resort, found in reached},
                             "time": now.isoformat(timespec="seconds")})
        title = mode.title(f"{top.name}: {outlook.average_cm:.1f} cm of snow expected, most on {day_text(outlook.best_day)}")
        text = f"The forecast for each resort below reaches the alert amount of {alert_cm:g} cm.\n\n{report_text(reached, now)}"
        issue = issues.create(title, f"{mode.mark}alert {memory} -->\n{text}", for_owner=True)
        print(f"The alert is issue {issue['number']}.")
        return
    if reached:
        print(f"No alert: the one of {last.time.astimezone(TORONTO):%Y-%m-%d %H:%M} named {last.highest_cm} cm.")
    else:
        print(f"No alert: no resort reaches {alert_cm} cm.")
    if quiet:
        issues.assign_when_never_done(last.issue)
