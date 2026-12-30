import contextlib
import io
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest import mock

from snow_watch import Stop
from snow_watch.alerts import send_alert
from snow_watch.issues import Issues
from snow_watch.mode import Mode
from snow_watch.resorts import RESORTS
from snow_watch.snow import Outlook
from tests.fake_github import ENVIRONMENT, FakeGitHub

NOW = datetime(2026, 1, 10, 17, 17, tzinfo=timezone.utc)  # Noon in Toronto.
DAY = timedelta(days=1)


def rows(**averages):
    """Rows in the order of the arguments. Big_White=20 is Big White with an average of 20 cm."""
    return [(RESORTS[name.replace("_", " ")], Outlook(cm, cm - 2, cm + 2, date(2026, 1, 12), 1.0))
            for name, cm in averages.items()]


class AlertsTest(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub(self)

    def send(self, found, now=NOW, amount=15, mode=Mode()):
        """Says if the run made an alert."""
        before = len(self.github.issues)
        issues = Issues(ENVIRONMENT)
        self.log = io.StringIO()
        with contextlib.redirect_stdout(self.log):
            send_alert(issues, issues.all(), mode, found, amount, now)
        return len(self.github.issues) > before

    def test_the_alert_names_the_resorts_that_reach_the_amount(self):
        self.assertTrue(self.send(rows(Stowe=15.0, Bromont=14.9, Big_White=22.5)))
        [alert] = self.github.issues
        self.assertEqual(alert["title"], "Big White: 22.5 cm of snow expected, most on Monday, January 12")
        self.assertEqual(alert["assignees"], [{"login": "Someone"}])
        lines = alert["body"].split("\n")
        self.assertEqual(lines[0], '<!-- snow-watch alert {"averages": {"Big White": 22.5, "Stowe": 15.0}, '
                                   '"time": "2026-01-10T17:17:00+00:00"} -->')
        self.assertEqual([line.split("]")[0] for line in lines if line.startswith("| [")], ["| [Big White", "| [Stowe"])
        self.assertEqual(lines[1], "The forecast for each resort below reaches the alert amount of 15 cm.")
        self.assertIn("All numbers are forecasts", alert["body"])
        self.assertIn("(https://open-meteo.com/)", alert["body"])

    def test_an_issue_without_text_is_no_alert(self):
        self.github.add(None)
        self.assertTrue(self.send(rows(Stowe=20)))

    def test_no_alert_below_the_amount(self):
        self.assertFalse(self.send(rows(Stowe=14.9)))

    def test_quiet_days_and_much_more_snow(self):
        self.assertTrue(self.send(rows(Stowe=20)))
        self.assertFalse(self.send(rows(Stowe=25), NOW + DAY))
        self.assertTrue(self.send(rows(Stowe=30), NOW + DAY))
        # From here the second alert counts, with its 30 cm and its day.
        self.assertFalse(self.send(rows(Stowe=39.9), NOW + 2 * DAY))
        self.assertFalse(self.send(rows(Stowe=20), NOW + 3 * DAY))
        self.assertTrue(self.send(rows(Stowe=20), NOW + 4 * DAY))

    def test_the_last_quiet_day_ends_at_midnight_in_toronto(self):
        self.assertTrue(self.send(rows(Stowe=20)))
        midnight = datetime(2026, 1, 13, 5, tzinfo=timezone.utc)
        self.assertFalse(self.send(rows(Stowe=20), midnight - timedelta(minutes=1)))
        self.assertTrue(self.send(rows(Stowe=20), midnight))

    def test_the_day_of_the_last_alert_is_also_a_day_in_toronto(self):
        late = datetime(2026, 1, 11, 4, 17, tzinfo=timezone.utc)  # January 10, 23:17 in Toronto.
        self.assertTrue(self.send(rows(Stowe=20), late))
        self.assertTrue(self.send(rows(Stowe=20), datetime(2026, 1, 13, 17, tzinfo=timezone.utc)))

    def test_the_newest_alert_counts_and_not_the_one_with_the_most_snow(self):
        self.assertTrue(self.send(rows(Stowe=30)))
        self.assertTrue(self.send(rows(Stowe=20), NOW + 4 * DAY))
        self.assertFalse(self.send(rows(Stowe=20), NOW + 5 * DAY))

    def test_the_highest_average_of_the_alert_counts_for_each_resort(self):
        self.assertTrue(self.send(rows(Stowe=20, Bromont=16)))
        self.assertFalse(self.send(rows(Stowe=15, Bromont=29.9, Jay_Peak=18)))
        self.assertTrue(self.send(rows(Jay_Peak=30)))

    def test_10_cm_more_in_spite_of_binary_fractions(self):
        for tenths in range(150, 400):
            with self.subTest(tenths):
                self.github.issues.clear()
                self.assertTrue(self.send(rows(Stowe=tenths / 10)))
                self.assertFalse(self.send(rows(Stowe=(tenths + 99) / 10)))
                self.assertTrue(self.send(rows(Stowe=(tenths + 100) / 10)))

    def test_a_closed_alert_still_counts(self):
        self.assertTrue(self.send(rows(Stowe=20)))
        self.github.issues[0]["state"] = "closed"
        self.assertFalse(self.send(rows(Stowe=20)))

    def test_trials_and_the_real_alerts_do_not_see_each_other(self):
        for mode in (Mode(), Mode("a"), Mode("ab")):
            self.assertTrue(self.send(rows(Stowe=20), mode=mode))
            self.assertFalse(self.send(rows(Stowe=20), mode=mode))
        self.assertEqual(self.github.issues[1]["title"][:16], "[trial a] Stowe:")
        self.assertTrue(self.github.issues[1]["body"].startswith('<!-- snow-watch trial a alert {"averages"'))

    def test_an_alert_that_cannot_be_read_stops_the_run(self):
        for memory in ('{"averages": {"Stowe": 20}', '{}', '{"averages": {}, "time": "2026-01-10T17:17:00+00:00"}',
                       '{"averages": {"Stowe": 20}, "time": "2026-01-10T17:17:00"}',
                       'null', '{"averages": {"Stowe": 20}, "time": "2026-01-10T17:17:00+00:00"} x',
                       '{"averages": {"Stowe": "NaN"}, "time": "2026-01-10T17:17:00+00:00"}',
                       '{"averages": {"Stowe": "x"}, "time": "2026-01-10T17:17:00+00:00"}',
                       '{"averages": 20, "time": "2026-01-10T17:17:00+00:00"}'):
            self.github.issues.clear()
            self.github.add(f"<!-- snow-watch alert {memory} -->")
            with self.subTest(memory), self.assertRaisesRegex(Stop, "the alert in issue 1"):
                self.send(rows(Stowe=20))
            self.assertEqual(len(self.github.issues), 1)

    def test_an_alert_that_reaches_nobody_is_assigned_by_the_next_run(self):
        self.github.assignable.clear()
        for _ in range(2):  # It fails until somebody is notified.
            with self.assertRaisesRegex(Stop, "did not assign issue 1 to Someone"):
                self.send(rows(Stowe=20))
        self.github.assignable.add("someone")
        # Also when the snow is gone from the forecast. After that, all is quiet.
        self.assertFalse(self.send(rows(Stowe=5)))
        self.assertFalse(self.send(rows(Stowe=20)))
        self.assertEqual((len(self.github.issues), self.github.notifications()), (1, [1]))

    def test_a_run_that_ends_before_it_reads_the_answer_makes_one_issue_and_one_notification(self):
        for assignable, notified in ((set(), []), ({"someone"}, [1])):
            with self.subTest(assignable):
                self.github.issues.clear()
                self.github.events.clear()
                self.github.assignable = assignable
                with mock.patch.object(Issues, "check_owner", side_effect=KeyboardInterrupt), \
                        self.assertRaises(KeyboardInterrupt):
                    self.send(rows(Stowe=20))
                self.assertEqual(self.github.notifications(), notified)
                self.github.assignable = {"someone"}
                self.assertFalse(self.send(rows(Stowe=20)))
                self.assertFalse(self.send(rows(Stowe=20)))
                self.assertEqual((len(self.github.issues), self.github.notifications()), (1, [1]))

    def test_an_owner_who_removes_the_assignment_or_closes_the_alert_hears_nothing_again(self):
        self.assertTrue(self.send(rows(Stowe=20)))
        self.github.events[1] += [{"event": "closed"}, {"event": "unassigned", "assignee": {"login": "Someone"}}]
        self.github.issues[0].update(state="closed", assignees=[])
        self.assertFalse(self.send(rows(Stowe=20), NOW + DAY))
        self.assertFalse(self.send(rows(Stowe=20), NOW + 2 * DAY))
        self.assertEqual((self.github.issues[0]["assignees"], self.github.notifications()), ([], [1]))

    def test_only_an_assignment_of_the_owner_counts(self):
        self.assertTrue(self.send(rows(Stowe=20)))
        self.github.events[1] = [{"event": "labeled"}, {"event": "assigned", "assignee": {"login": "other"}},
                                 {"event": "assigned", "assignee": None},
                                 {"event": "unassigned", "assignee": {"login": "Someone"}}]
        self.github.issues[0]["assignees"] = [{"login": "other"}]
        self.send(rows(Stowe=20))
        self.assertEqual(self.github.issues[0]["assignees"], [{"login": "other"}, {"login": "Someone"}])

    def test_an_alert_after_its_quiet_days_is_left_alone(self):
        self.github.assignable.clear()
        with self.assertRaises(Stop):
            self.send(rows(Stowe=20))
        self.github.assignable.add("someone")
        self.assertFalse(self.send(rows(Stowe=5), NOW + 3 * DAY))
        self.assertEqual(self.github.notifications(), [])


if __name__ == "__main__":
    unittest.main()
