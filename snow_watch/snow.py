"""Works out the new snow at one resort from three weather forecasts."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo

SNOW_CM_PER_MM = 1.2
SNOW_AT_MOST_C = 1.0


@dataclass(frozen=True)
class Hour:
    """One hour of a forecast.

    `end` is the time that Open-Meteo gives. The water is the sum of the hour before it, and
    the temperature is the one at `end` (open-meteo.com/en/docs, "Preceding hour sum" and
    "Instant").
    """
    end: datetime
    water_mm: float
    temperature_c: float

    @property
    def snow_cm(self) -> float:
        return self.water_mm * SNOW_CM_PER_MM if self.temperature_c <= SNOW_AT_MOST_C else 0.0

    @property
    def rain_mm(self) -> float:
        return 0.0 if self.temperature_c <= SNOW_AT_MOST_C else self.water_mm


@dataclass(frozen=True)
class Outlook:
    """The numbers that a person sees, rounded to 0.1.

    The alert rules use these same numbers. So 15.0 on the page is always enough for an
    amount of 15, and the small errors of binary fractions decide nothing.
    """
    average_cm: float
    lowest_cm: float
    highest_cm: float
    best_day: date | None  # None when the average is 0.0.
    rain_mm: float


def work_out(forecasts: dict[str, list[Hour]], zone: tzinfo) -> Outlook:
    """Takes the hours of each forecast, by the name of the forecast.

    A day is a day in `zone`, the local time of the resort. An hour belongs to the day in
    which it starts, so the snow from 23:00 to 24:00 counts for the day that ends then. Of two
    days with the same snow, the earlier one is the best day.
    """
    totals = [sum(hour.snow_cm for hour in hours) for hours in forecasts.values()]
    days: defaultdict[date, float] = defaultdict(float)
    for hours in forecasts.values():
        for hour in hours:
            start = hour.end - timedelta(hours=1)
            days[start.astimezone(zone).date()] += hour.snow_cm / len(forecasts)
    best = min(days, key=lambda day: (-round(days[day], 6), day))
    average = round(sum(totals) / len(totals), 1)
    return Outlook(
        average_cm=average,
        lowest_cm=round(min(totals), 1),
        highest_cm=round(max(totals), 1),
        best_day=best if average > 0 else None,
        rain_mm=round(sum(hour.rain_mm for hours in forecasts.values() for hour in hours) / len(forecasts), 1),
    )
