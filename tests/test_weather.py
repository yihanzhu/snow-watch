import contextlib
import copy
import io
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from unittest import mock

from snow_watch import Stop
from snow_watch.resorts import RESORTS
from snow_watch.weather import read_forecasts, window
from snow_watch.web import NoAnswer

START = datetime(2026, 1, 10, 10, 17, 30, tzinfo=timezone.utc)
FIRST = datetime(2026, 1, 10, 11, tzinfo=timezone.utc)
STOWE, BROMONT = RESORTS["Stowe"], RESORTS["Bromont"]
MODELS = ("gfs_seamless", "gem_seamless", "ecmwf_ifs025")


def place(water=1.0):
    """An answer for one resort, with an hour before and an hour after the ones that count."""
    hourly = {"time": [int((FIRST + timedelta(hours=n)).timestamp()) for n in range(-1, 73)]}
    for n, model in enumerate(MODELS):
        hourly[f"precipitation_{model}"] = [99.0] + 72 * [water + n] + [99.0]
        hourly[f"temperature_2m_{model}"] = [-1.0 - n] * 74
    return {"hourly": hourly}


def with_gap(good, model, value=None):
    bad = copy.deepcopy(good)
    bad["hourly"][f"precipitation_{model}"][5] = value
    return bad


class WeatherTest(unittest.TestCase):
    def read(self, resorts, *answers):
        """Gives the forecasts, the waits and the addresses. An answer can be an exception."""
        self.log = io.StringIO()
        with mock.patch("snow_watch.weather.ask", side_effect=answers) as ask, \
                mock.patch("snow_watch.weather.time.sleep") as sleep, contextlib.redirect_stdout(self.log):
            try:
                return read_forecasts("http://weather", resorts, START)
            finally:
                self.waits = [call.args[0] for call in sleep.call_args_list]
                self.addresses = [call.args[1] for call in ask.call_args_list]

    def query(self, n):
        return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.addresses[n]).query))

    def test_the_window_is_72_hours_from_the_hour_of_the_start(self):
        ends = window(START)
        self.assertEqual((len(ends), ends[0], ends[-1]), (72, FIRST, FIRST + timedelta(hours=71)))

    def test_one_request_asks_for_all_resorts_halfway_up(self):
        self.read([STOWE, BROMONT], [place(), place()])
        self.assertEqual(len(self.addresses), 1)
        self.assertTrue(self.addresses[0].startswith("http://weather/v1/forecast?"))
        self.assertEqual(self.query(0), {
            "latitude": "44.5264,45.2953", "longitude": "-72.797,-72.637", "elevation": "747.5,372.5",
            "hourly": "precipitation,temperature_2m", "models": "gfs_seamless,gem_seamless,ecmwf_ifs025",
            "start_hour": "2026-01-10T11:00", "end_hour": "2026-01-13T10:00",
            "timeformat": "unixtime", "timezone": "GMT"})

    def test_gives_each_resort_its_own_hours(self):
        found = self.read([STOWE, BROMONT], [place(1), place(5)])
        self.assertEqual(self.waits, [])
        self.assertEqual({name: list(models) for name, models in found.items()},
                         {"Stowe": ["GFS", "GEM", "ECMWF"], "Bromont": ["GFS", "GEM", "ECMWF"]})
        for name, water in (("Stowe", 1), ("Bromont", 5)):
            for n, hours in enumerate(found[name].values()):
                self.assertEqual([hour.end for hour in hours], window(START))
                self.assertEqual({(hour.water_mm, hour.temperature_c) for hour in hours}, {(water + n, -1 - n)})

    def test_the_answer_for_one_resort_is_no_list(self):
        self.assertEqual(self.read([STOWE], place(3))["Stowe"]["GFS"][0].water_mm, 3)

    def test_tries_again_after_1_and_5_minutes(self):
        found = self.read([STOWE], NoAnswer("HTTP 429"), NoAnswer("HTTP 500"), place(2))
        self.assertEqual(self.waits, [60, 300])
        self.assertEqual(found["Stowe"]["GEM"][0].water_mm, 3)
        self.assertIn("HTTP 429. Tries again in 60 seconds.", self.log.getvalue())

    def test_stops_after_the_third_try(self):
        with self.assertRaisesRegex(Stop, "cannot read all forecasts: HTTP 500"):
            self.read([STOWE], NoAnswer("HTTP 429"), NoAnswer("HTTP 429"), NoAnswer("HTTP 500"))
        self.assertEqual(self.waits, [60, 300])

    def test_a_gap_reads_only_that_resort_again_and_keeps_the_rest(self):
        found = self.read([STOWE, BROMONT], [place(1), with_gap(place(1), "gem_seamless")], place(7))
        self.assertEqual(self.waits, [60])
        self.assertEqual(self.query(1)["latitude"], "45.2953")
        self.assertEqual([hours[0].water_mm for hours in found["Bromont"].values()], [1, 8, 3])
        self.assertEqual(list(found["Bromont"]), ["GFS", "GEM", "ECMWF"])
        self.assertIn("a gap in GEM for Bromont", self.log.getvalue())

    def test_a_gap_that_stays_stops_the_run(self):
        bad = with_gap(place(), "ecmwf_ifs025")
        with self.assertRaisesRegex(Stop, "a gap in ECMWF for Stowe"):
            self.read([STOWE], bad, bad, bad)

    def test_what_counts_as_a_gap(self):
        good = place()
        no_model = copy.deepcopy(good)
        del no_model["hourly"]["temperature_2m_gfs_seamless"]
        no_temperature = copy.deepcopy(good)
        no_temperature["hourly"]["temperature_2m_gem_seamless"][5] = None
        short = copy.deepcopy(good)
        short["hourly"]["time"] = short["hourly"]["time"][:50]
        for bad in (with_gap(good, "gfs_seamless", "1"), with_gap(good, "gfs_seamless", -1),
                    with_gap(good, "gfs_seamless", float("nan")), with_gap(good, "gfs_seamless", True), no_model,
                    no_temperature, short,
                    {"error": True}, {"hourly": None}):
            with self.subTest(str(bad)[:60]):
                self.read([STOWE], bad, good)
                self.assertEqual(self.waits, [60])

    def test_an_answer_with_another_number_of_places(self):
        for bad in ([place()], [], "text", None):
            with self.subTest(str(bad)[:20]):
                self.read([STOWE, BROMONT], bad, [place(), place()])
                self.assertEqual(self.waits, [60])
                self.assertIn("another number of places", self.log.getvalue())


if __name__ == "__main__":
    unittest.main()
