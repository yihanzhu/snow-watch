"""Runs the whole program, with saved forecasts and a GitHub in memory."""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from unittest import mock

from snow_watch.__main__ import main
from snow_watch.web import NoAnswer
from tests.fake_github import ENVIRONMENT, FakeGitHub

NOON = datetime(2026, 1, 10, 17, 17, tzinfo=timezone.utc)  # In Toronto.


class RunTest(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub(self)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = os.path.join(folder.name, "settings.json")
        with open(self.settings, "w", encoding="utf-8") as file:
            json.dump({"resorts": ["Bromont", "Sun Peaks"]}, file)

    def start(self, average, day=0, mode="live", minutes=0, **more):
        """Runs with an average for Sun Peaks. None cuts the run off from the weather service.

        `minutes` is how long the run reads the forecasts.
        """
        now = NOON + timedelta(days=day)

        def weather(service, url):
            self.weather_url = url
            if average is None:
                raise NoAnswer("Open-Meteo did not answer")
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
            first = datetime.fromisoformat(query["start_hour"] + "+00:00")
            # The snow falls from 23:00 to 24:00 on January 11 in Pacific time. In UTC that is January 12.
            places = []
            for snow in (1.2, average):
                hourly = {"time": [int((first + timedelta(hours=n)).timestamp()) for n in range(72)]}
                for model, part in (("gfs_seamless", 0.5), ("gem_seamless", 1), ("ecmwf_ifs025", 1.5)):
                    hourly[f"precipitation_{model}"] = [0] * 38 + [snow / 1.2 * part] + [0] * 33
                    hourly[f"temperature_2m_{model}"] = [-3] * 72
                places.append({"hourly": hourly})
            return places

        out = io.StringIO()
        with mock.patch("snow_watch.weather.ask", weather), mock.patch("snow_watch.weather.time.sleep"), \
                mock.patch("snow_watch.__main__.datetime", wraps=datetime) as clock, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            clock.now.side_effect = [now, now + timedelta(minutes=minutes)]
            code = main(["--settings", self.settings], {**ENVIRONMENT, "SNOW_MODE": mode, **more})
        self.lines = out.getvalue().splitlines()
        return code

    def alerts(self):
        return [issue["title"] for issue in self.github.issues if " alert {" in issue["body"]]

    def test_a_good_run(self):
        self.assertEqual(self.start(20), 0)
        self.assertEqual(self.lines[0], "Follows Bromont, Sun Peaks. The alert amount is 15 cm.")

    def test_the_exit_code_of_the_program(self):
        done = subprocess.run([sys.executable, "-m", "snow_watch", "--settings", "/nowhere"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 1)
        self.assertRegex(done.stdout.splitlines()[-1], "^::error::cannot open the settings file")

    def test_the_amount_of_the_settings_file_counts(self):
        with open(self.settings, "w", encoding="utf-8") as file:
            json.dump({"resorts": ["Bromont", "Sun Peaks"], "alert_cm": 30}, file)
        self.assertEqual(self.start(20), 0)
        self.assertEqual(self.lines[0], "Follows Bromont, Sun Peaks. The alert amount is 30 cm.")
        self.assertEqual(self.alerts(), [])

    def test_a_trial_can_have_its_own_amount(self):
        self.assertEqual(self.start(20, mode="trial", SNOW_TRIAL="x", SNOW_AMOUNT="5"), 0)
        self.assertEqual(self.lines[0], "Follows Bromont, Sun Peaks. The alert amount is 5.0 cm.")

    def test_a_run_sends_the_alert_and_writes_the_page(self):
        self.assertEqual(self.start(20), 0)
        alert, page = self.github.issues
        self.assertEqual(alert["title"], "Sun Peaks: 20.0 cm of snow expected, most on Sunday, January 11")
        self.assertNotIn("Bromont", alert["body"])
        self.assertEqual(page["title"], "Snow now")
        self.assertRegex(page["body"], r"Sun Peaks\]\(\S+\) \| 20.0 cm \| 10.0 to 30.0 cm "
                                       r"\| Sunday, January 11 .*\n\| \[Bromont\]")
        self.assertTrue(self.weather_url.startswith("https://api.open-meteo.com/"))

    def test_the_days_after_an_alert(self):
        for day, average, count in ((0, 20, 1), (1, 25, 1), (1, 30, 2), (3, 20, 2), (4, 20, 3)):
            self.assertEqual(self.start(average, day), 0)
            self.assertEqual(len(self.alerts()), count, f"day {day}, {average} cm")

    def test_the_day_of_the_alert_is_the_day_on_which_it_is_sent(self):
        # The run starts at 23:53 in Toronto, 11 hours and 36 minutes after NOON.
        self.assertEqual(self.start(20, day=11.6 / 24, minutes=10), 0)
        self.assertIn('"time": "2026-01-11T05:03', self.github.issues[0]["body"])
        self.assertIn("Updated Sunday, January 11, 2026, at 00:03", self.github.issues[1]["body"])
        self.start(20, day=3)
        self.assertEqual(len(self.alerts()), 1)

    def test_the_log_holds_each_hour_that_the_result_comes_from(self):
        self.start(20)
        rows = [line.split("|") for line in self.lines if re.match(r"2026-\d\d-\d\d \d\d:00 to ", line)]
        self.assertEqual(len(rows), 2 * 72)
        self.assertEqual(rows[72][0].strip(), "2026-01-10 09:00 to 10:00")  # Sun Peaks has Pacific time.
        totals = [sum(float(row[n].split()[0]) * 1.2 for row in rows[72:]) for n in (1, 2, 3)]
        self.assertEqual([round(total, 1) for total in totals], [10, 20, 30])
        self.assertIn("Sun Peaks, 1639.0 m, local time. Water in mm and temperature in °C of GFS, GEM, ECMWF:", self.lines)
        self.assertIn("Sun Peaks: 20.0 cm of snow, 10.0 to 30.0 cm, best day 2026-01-11, 0.0 mm of rain", self.lines)

    def test_a_run_without_weather_fails_and_changes_nothing(self):
        self.start(20)
        before = json.dumps(self.github.issues)
        self.github.calls.clear()
        self.assertEqual(self.start(None, day=5), 1)
        self.assertEqual(self.lines[-1], "::error::cannot read all forecasts: Open-Meteo did not answer")
        self.assertEqual(json.dumps(self.github.issues), before)
        self.assertEqual(self.github.changes(), [])

    def test_a_trial_can_have_its_own_weather_address(self):
        self.start(20)
        self.assertTrue(self.weather_url.startswith("https://api.open-meteo.com/v1/"))
        self.start(20, mode="trial", SNOW_TRIAL="x", SNOW_WEATHER_URL="http://other")
        self.assertTrue(self.weather_url.startswith("http://other/v1/"))

    def test_a_trial_changes_no_real_issue(self):
        self.start(20)
        before = json.dumps(self.github.issues)
        trial = {"mode": "trial", "SNOW_TRIAL": "x", "SNOW_AMOUNT": "5", "SNOW_WEATHER_URL": "http://other"}
        self.assertEqual(self.start(6, **trial), 0)
        self.assertTrue(self.weather_url.startswith("http://other/v1/"))
        self.assertEqual(json.dumps(self.github.issues[:2]), before)
        self.assertEqual([issue["title"] for issue in self.github.issues[2:]],
                         ["[trial x] Sun Peaks: 6.0 cm of snow expected, most on Sunday, January 11", "[trial x] Snow now"])
        self.assertEqual(self.github.pinned, {"I_2"})
        self.github.issues[3]["state"] = "closed"
        self.assertEqual(self.start(6, **trial), 0)
        self.assertEqual((len(self.github.issues), self.github.issues[3]["state"]), (4, "open"))

    def test_the_page_is_new_when_the_alert_fails(self):
        self.github.assignable.clear()
        self.assertEqual(self.start(20), 1)
        self.assertRegex(self.lines[-1], "^::error::GitHub did not assign issue 1 to Someone")
        self.assertEqual(self.github.issues[1]["title"], "Snow now")

    def test_the_alert_goes_out_when_the_page_fails(self):
        self.github.graphql_error = "No access"
        self.assertEqual(self.start(20), 1)
        self.assertEqual(len(self.alerts()), 1)
        self.assertEqual(self.lines[-1], "::error::GitHub cannot pin the page: No access")

    def test_when_both_fail_the_error_line_names_both(self):
        self.github.assignable.clear()
        self.github.graphql_error = "No access"
        self.assertEqual(self.start(20), 1)
        self.assertEqual(self.lines[-1], "::error::GitHub did not assign issue 1 to Someone, so nobody was notified; "
                                         "and GitHub cannot pin the page: No access")


if __name__ == "__main__":
    unittest.main()
