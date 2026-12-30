"""The settings file: which resorts to follow, and from what amount of snow to send an alert."""

import json
from dataclasses import dataclass

from snow_watch import Stop
from snow_watch.resorts import RESORTS, Resort

DEFAULT_ALERT_CM = 15
MOST_ALERT_CM = 1000


@dataclass(frozen=True)
class Settings:
    resorts: tuple[Resort, ...]
    alert_cm: float


def check_amount(value: object, name: str) -> float:
    """Gives the alert amount back, or stops when it is no useful number.

    `True` is a number for Python. The comparison also refuses NaN and infinity, which
    Python's JSON reader accepts.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= MOST_ALERT_CM:
        raise Stop(f"{name} must be a number of centimetres above 0 and at most {MOST_ALERT_CM}, "
                   f"not {json.dumps(value)[:80]}")
    return value


def no_name_twice(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Without this, the JSON reader takes the last of two equal names and says nothing."""
    found = dict(pairs)
    if len(found) != len(pairs):
        names = [name for name, _ in pairs]
        raise Stop(f"the settings file names {json.dumps(max(names, key=names.count))} twice")
    return found


def read_settings(path: str) -> Settings:
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file, object_pairs_hook=no_name_twice)
    except OSError as error:
        raise Stop(f"cannot open the settings file {path}: {error.strerror}") from error
    except ValueError as error:  # Text that is not JSON, or not UTF-8.
        raise Stop(f"the settings file is not correct JSON: {error}") from error
    if not isinstance(data, dict):
        raise Stop('the settings file must hold an object, such as {"resorts": ["Bromont"]}')
    for name in data:
        if name not in ("resorts", "alert_cm"):
            raise Stop(f'the settings file holds {json.dumps(name)}, but only "resorts" and "alert_cm" mean something')
    names = data.get("resorts")
    if not isinstance(names, list) or not names:
        raise Stop('"resorts" in the settings file must be a list with at least one resort')
    for name in names:
        if not isinstance(name, str) or name not in RESORTS:
            raise Stop(f"the settings file follows {json.dumps(name)}, which is not in the list of resorts. "
                       f"The list holds {', '.join(RESORTS)}")
        if names.count(name) > 1:
            raise Stop(f"the settings file follows {json.dumps(name)} twice")
    amount = check_amount(data.get("alert_cm", DEFAULT_ALERT_CM), '"alert_cm" in the settings file')
    return Settings(tuple(RESORTS[name] for name in names), amount)
