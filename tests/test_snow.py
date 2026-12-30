import unittest
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from snow_watch.snow import Hour, work_out

TORONTO = ZoneInfo("America/Toronto")
START = datetime(2026, 1, 10, 5, tzinfo=timezone.utc)  # Midnight in Toronto.


def hours(*values, start=START):
    """Makes one hour after another from pairs of water and temperature."""
    return [Hour(start + timedelta(hours=n + 1), water, temperature)
            for n, (water, temperature) in enumerate(values)]


class SnowTest(unittest.TestCase):
    def test_a_millimetre_at_1_degree_or_colder_is_snow_and_warmer_is_rain(self):
        self.assertAlmostEqual(Hour(START, 10, 1.0).snow_cm, 12)
        self.assertEqual(Hour(START, 10, 1.0).rain_mm, 0)
        self.assertAlmostEqual(Hour(START, 10, -20).snow_cm, 12)
        self.assertEqual(Hour(START, 10, 1.1).snow_cm, 0)
        self.assertEqual(Hour(START, 10, 1.1).rain_mm, 10)

    def test_average_lowest_highest_and_rain(self):
        outlook = work_out({
            "a": hours((10, -5), (3, 2)),   # 12 cm of snow, 3 mm of rain
            "b": hours((20, 0), (0, 2)),    # 24 cm, 0 mm
            "c": hours((2, -1), (6, 4)),    # 2.4 cm, 6 mm
        }, TORONTO)
        self.assertEqual((outlook.average_cm, outlook.lowest_cm, outlook.highest_cm), (12.8, 2.4, 24.0))
        self.assertEqual(outlook.rain_mm, 3.0)

    def test_the_best_day_comes_from_the_average(self):
        day = 24 * [(0, -5)]
        first, second = [(5, -5), *day[1:]], [(4, -5), *day[1:]]
        outlook = work_out({
            "a": hours(*first, *day),           # 5 mm on the first day
            "b": hours(*day, *second),          # 4 mm on the second day
            "c": hours(*day, *second),
        }, TORONTO)
        self.assertEqual(outlook.best_day, date(2026, 1, 11))

    def test_of_two_equal_days_the_earlier_one_is_the_best(self):
        day = [(0.1, -5)] * 10 + 14 * [(0, -5)]
        other = [(1.0, -5)] + 23 * [(0, -5)]  # The same water, but not the same binary fraction.
        for order in (day + other, other + day):
            self.assertEqual(work_out({"a": hours(*order)}, TORONTO).best_day, date(2026, 1, 10))

    def test_an_hour_belongs_to_the_local_day_in_which_it_starts(self):
        midnight = datetime(2026, 1, 11, 5, tzinfo=timezone.utc)  # In Toronto.
        self.assertEqual(work_out({"a": [Hour(midnight, 5, -5)]}, TORONTO).best_day, date(2026, 1, 10))
        later = [Hour(midnight + timedelta(hours=1), 5, -5)]
        self.assertEqual(work_out({"a": later}, TORONTO).best_day, date(2026, 1, 11))
        self.assertEqual(work_out({"a": later}, ZoneInfo("America/Vancouver")).best_day, date(2026, 1, 10))

    def test_no_snow_has_no_best_day(self):
        outlook = work_out({"a": hours((4, 5)), "b": hours((0, -5))}, TORONTO)
        self.assertEqual((outlook.average_cm, outlook.best_day, outlook.rain_mm), (0, None, 2.0))

    def test_an_average_that_rounds_to_0_has_no_best_day(self):
        outlook = work_out({"a": hours((0.04, -5)), "b": hours((0, -5))}, TORONTO)
        self.assertEqual((outlook.average_cm, outlook.best_day), (0.0, None))

    def test_numbers_are_rounded_to_a_tenth(self):
        # 125 hours of 0.1 mm are 15 cm. The plain sum of the binary fractions is a bit less or more.
        outlook = work_out({"a": hours(*125 * [(0.1, 0)])}, TORONTO)
        self.assertEqual((outlook.average_cm, outlook.lowest_cm, outlook.highest_cm), (15.0, 15.0, 15.0))
        outlook = work_out({"a": hours((1.11, 0), (0.11, 5)), "b": hours((2.22, 0), (0.12, 5))}, TORONTO)
        self.assertEqual((outlook.average_cm, outlook.lowest_cm, outlook.highest_cm, outlook.rain_mm),
                         (2.0, 1.3, 2.7, 0.1))


if __name__ == "__main__":
    unittest.main()
