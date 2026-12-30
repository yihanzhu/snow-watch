import contextlib
import io
import unittest
from datetime import date, datetime, timezone
from unittest import mock

from snow_watch import Stop
from snow_watch.issues import Issues
from snow_watch.mode import Mode
from snow_watch.page import update_page
from snow_watch.resorts import RESORTS
from snow_watch.snow import Outlook
from tests.fake_github import ENVIRONMENT, FakeGitHub

NOW = datetime(2026, 1, 11, 4, 17, tzinfo=timezone.utc)  # The evening before in Toronto.
ROWS = [
    (RESORTS["Bromont"], Outlook(3.0, 0.0, 9.5, date(2026, 1, 12), 4.2)),
    (RESORTS["Big White"], Outlook(21.4, 18.0, 25.3, date(2026, 1, 11), 0.0)),
    (RESORTS["Stowe"], Outlook(0.0, 0.0, 0.0, None, 12.0)),
]


class PageTest(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub(self)

    def update(self, mode=Mode(), rows=ROWS):
        issues = Issues(ENVIRONMENT)
        with contextlib.redirect_stdout(io.StringIO()):
            update_page(issues, issues.all(), mode, rows, NOW)

    def test_the_first_run_makes_the_page_and_pins_it(self):
        self.update()
        [page] = self.github.issues
        self.assertEqual((page["title"], page["assignees"]), ("Snow now", []))
        self.assertEqual(self.github.pinned, {"I_1"})
        lines = page["body"].split("\n")
        self.assertEqual(lines[0], "<!-- snow-watch page -->")
        self.assertEqual(lines[1], "Updated Saturday, January 10, 2026, at 23:17 Toronto time.")
        self.assertEqual([line for line in lines if line.startswith("|")], [
            "| Resort | New snow | Lowest to highest | Best day | Rain |",
            "| --- | ---: | ---: | --- | ---: |",
            "| [Big White](https://www.bigwhite.com/daily-snow-report) | 21.4 cm | 18.0 to 25.3 cm "
            "| Sunday, January 11 | 0.0 mm |",
            "| [Bromont](https://www.bromontmontagne.com/en/detailed-conditions/) | 3.0 cm | 0.0 to 9.5 cm "
            "| Monday, January 12 | 4.2 mm |",
            "| [Stowe](https://www.stowe.com/the-mountain/mountain-conditions/snow-and-weather-report.aspx) "
            "| 0.0 cm | 0.0 to 0.0 cm | none | 12.0 mm |",
        ])
        self.assertIn("All numbers are forecasts", page["body"])
        self.assertIn("Lowest to highest is the snow of the forecast with the least", page["body"])
        self.assertIn("(https://open-meteo.com/)", page["body"])

    def test_the_next_run_rewrites_the_same_page(self):
        self.update()
        self.github.calls.clear()
        self.update(rows=ROWS[:1])
        [page] = self.github.issues
        self.assertNotIn("Big White", page["body"])
        self.assertEqual(self.github.changes(), [("PATCH", "/repos/someone/private/issues/1")])

    def test_opens_a_closed_page_and_pins_it_again(self):
        self.update()
        self.github.issues[0].update(state="closed", title="Old")
        self.github.pinned.clear()
        self.update()
        [page] = self.github.issues
        self.assertEqual((page["state"], page["title"]), ("open", "Snow now"))
        self.assertEqual(self.github.pinned, {"I_1"})

    def test_makes_a_new_page_when_it_is_gone(self):
        self.github.add("<!-- snow-watch alert {} -->")
        self.github.add(None, title="Snow now")
        self.github.add("I copied <!-- snow-watch page -->")
        self.github.add("<!-- snow-watch page -->", pull_request={})
        self.update()
        self.assertEqual(len(self.github.issues), 5)
        self.assertEqual(self.github.pinned, {"I_5"})

    def test_finds_the_page_behind_a_hundred_other_issues(self):
        for number in range(250):
            self.github.add("<!-- snow-watch page -->" if number == 220 else "other", state="closed")
        self.update()
        self.assertEqual(len(self.github.issues), 250)
        self.assertEqual(self.github.issues[220]["state"], "open")

    def test_of_two_pages_the_oldest_one_counts(self):
        for _ in range(2):
            self.github.add("<!-- snow-watch page -->", state="closed")
        self.update()
        self.assertEqual([issue["state"] for issue in self.github.issues], ["open", "closed"])

    def test_an_answer_that_is_no_list_is_not_an_empty_list(self):
        for answer in ({}, None):
            with self.subTest(answer), mock.patch("snow_watch.issues.ask", return_value=answer), \
                    self.assertRaisesRegex(Stop, "no list of issues"):
                Issues(ENVIRONMENT).all()

    def test_a_trial_has_its_own_page_and_pins_nothing(self):
        self.update()
        before = dict(self.github.issues[0])
        self.github.pinned.clear()
        for _ in range(2):
            self.update(Mode("a"))
        self.update(Mode("ab"))
        self.assertEqual(self.github.issues[0], before)
        self.assertEqual([issue["title"] for issue in self.github.issues],
                         ["Snow now", "[trial a] Snow now", "[trial ab] Snow now"])
        self.assertTrue(self.github.issues[1]["body"].startswith("<!-- snow-watch trial a page -->\n"))
        self.assertEqual(self.github.pinned, set())

    def test_a_pin_that_fails_stops_the_run(self):
        self.github.graphql_error = "No access"
        with self.assertRaisesRegex(Stop, "cannot pin the page: No access"):
            self.update()

    def test_an_empty_variable_is_named(self):
        for name in ENVIRONMENT:
            with self.subTest(name), self.assertRaisesRegex(Stop, name + " is empty"):
                Issues({**ENVIRONMENT, name: ""})


if __name__ == "__main__":
    unittest.main()
