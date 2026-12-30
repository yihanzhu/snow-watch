import unittest

from snow_watch import Stop
from snow_watch.mode import Mode, read_mode


class ModeTest(unittest.TestCase):
    def test_a_real_run(self):
        mode = read_mode({"SNOW_MODE": "live", "SNOW_TRIAL": "", "SNOW_AMOUNT": "", "SNOW_WEATHER_URL": ""})
        self.assertEqual(mode, Mode("", None, "https://api.open-meteo.com"))
        self.assertEqual(mode.mark + "page -->", "<!-- snow-watch page -->")
        self.assertEqual(mode.title("Snow now"), "Snow now")

    def test_a_trial_has_its_own_name_amount_and_address(self):
        mode = read_mode({"SNOW_MODE": "trial", "SNOW_TRIAL": "check-1", "SNOW_AMOUNT": "2.5",
                          "SNOW_WEATHER_URL": "http://127.0.0.1:9/"})
        self.assertEqual(mode, Mode("check-1", 2.5, "http://127.0.0.1:9"))
        self.assertEqual(mode.mark + "page -->", "<!-- snow-watch trial check-1 page -->")
        self.assertEqual(mode.title("Snow now"), "[trial check-1] Snow now")

    def test_a_trial_without_an_amount_or_an_address(self):
        mode = read_mode({"SNOW_MODE": "trial", "SNOW_TRIAL": "a", "SNOW_AMOUNT": "", "SNOW_WEATHER_URL": ""})
        self.assertEqual(mode, Mode("a", None, "https://api.open-meteo.com"))

    def test_no_mark_is_the_start_of_the_mark_of_another_run(self):
        kinds = ("page -->", "alert {")
        # The names are the ones that come closest to another mark.
        marks = [Mode(name).mark + kind for name in ("", "a", "ab", "page", "alert", "trial") for kind in kinds]
        for one in marks:
            self.assertEqual([other for other in marks if other.startswith(one)], [one])

    def test_mistakes(self):
        for environment, words in (
            ({}, "SNOW_MODE must be"),
            ({"SNOW_MODE": "test"}, 'not "test"'),
            ({"SNOW_MODE": "live", "SNOW_TRIAL": "a"}, "a live run takes no"),
            ({"SNOW_MODE": "live", "SNOW_AMOUNT": "1"}, "a live run takes no"),
            ({"SNOW_MODE": "live", "SNOW_WEATHER_URL": "http://127.0.0.1:9"}, "a live run takes no"),
            ({"SNOW_MODE": "trial"}, "SNOW_TRIAL must be"),
            ({"SNOW_MODE": "trial", "SNOW_TRIAL": "A b"}, 'not "A b"'),
            ({"SNOW_MODE": "trial", "SNOW_TRIAL": "a\n"}, "SNOW_TRIAL must be"),
            ({"SNOW_MODE": "trial", "SNOW_TRIAL": "a", "SNOW_AMOUNT": "much"}, 'not "much"'),
            ({"SNOW_MODE": "trial", "SNOW_TRIAL": "a", "SNOW_AMOUNT": "0"}, "SNOW_AMOUNT must be"),
            ({"SNOW_MODE": "trial", "SNOW_TRIAL": "a", "SNOW_AMOUNT": "nan"}, "SNOW_AMOUNT must be"),
        ):
            with self.subTest(environment), self.assertRaises(Stop) as stop:
                read_mode(environment)
            self.assertIn(words, str(stop.exception))


if __name__ == "__main__":
    unittest.main()
