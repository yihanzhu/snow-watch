import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from snow_watch import Stop
from snow_watch.__main__ import main
from snow_watch.resorts import RESORTS
from snow_watch.settings import read_settings


class SettingsTest(unittest.TestCase):
    def file(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "settings.json")
        with open(path, "wb") as file:
            file.write(text if isinstance(text, bytes) else text.encode())
        return path

    def test_reads_the_resorts_and_the_amount(self):
        settings = read_settings(self.file('{"resorts": ["Sun Peaks", "Bromont"], "alert_cm": 22.5}'))
        self.assertEqual(settings.resorts, (RESORTS["Sun Peaks"], RESORTS["Bromont"]))
        self.assertEqual(settings.alert_cm, 22.5)

    def test_the_amount_is_15_when_the_file_names_none(self):
        self.assertEqual(read_settings(self.file('{"resorts": ["Stowe"]}')).alert_cm, 15)

    def test_the_smallest_and_the_largest_amount(self):
        for amount in (0.1, 1000):
            path = self.file(json.dumps({"resorts": ["Stowe"], "alert_cm": amount}))
            self.assertEqual(read_settings(path).alert_cm, amount)

    def test_each_mistake_stops_and_is_named(self):
        for text, words in {
            '{"resorts": ["Bromont", "Mount Nowhere"]}': '"Mount Nowhere", which is not in the list',
            '{"resorts": ["bromont"]}': '"bromont", which is not in the list',
            '{"resorts": [["Bromont"]]}': 'which is not in the list',
            '{"resorts": ["Bromont", "Stowe", "Bromont"]}': '"Bromont" twice',
            '{"resorts": []}': "at least one resort",
            '{"resorts": "Bromont"}': "must be a list",
            '{"alert_cm": 15}': "at least one resort",
            '{"resorts": ["Bromont"], "alert_cm": 0}': "above 0 and at most 1000, not 0",
            '{"resorts": ["Bromont"], "alert_cm": -3}': "not -3",
            '{"resorts": ["Bromont"], "alert_cm": 1001}': "not 1001",
            '{"resorts": ["Bromont"], "alert_cm": "15"}': 'not "15"',
            '{"resorts": ["Bromont"], "alert_cm": true}': "not true",
            '{"resorts": ["Bromont"], "alert_cm": null}': "not null",
            '{"resorts": ["Bromont"], "alert_cm": NaN}': "not NaN",
            '{"resorts": ["Bromont"], "alert_cm": Infinity}': "not Infinity",
            '{"resorts": ["Bromont"], "alert": 20}': 'holds "alert"',
            '{"resorts": ["Bromont"], "resorts": ["Stowe"]}': 'names "resorts" twice',
            '["Bromont"]': "must hold an object",
            '{"resorts": ["Bromont"],}': "not correct JSON",
            "": "not correct JSON",
            b'{"resorts": ["\xff"]}': "not correct JSON",
        }.items():
            with self.subTest(text), self.assertRaises(Stop) as stop:
                read_settings(self.file(text))
            self.assertIn(words, str(stop.exception))

    def test_a_file_that_is_not_there(self):
        with self.assertRaisesRegex(Stop, "cannot open the settings file /nowhere/settings.json"):
            read_settings("/nowhere/settings.json")

    def start(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args), {})
        return code, out.getvalue().splitlines(), err.getvalue()

    def test_a_mistake_ends_the_run_with_an_error_line(self):
        for args, words in (
            (["--settings", self.file('{"resorts": ["Mount\\nNowhere"]}')], "Nowhere"),
            (["--settings", self.file('{"resorts": ["Bromont"], "alert_cm": 0}')], "not 0"),
            ([], "wrong arguments"),
            (["--settings"], "wrong arguments"),
        ):
            with self.subTest(words):
                code, lines, _ = self.start(*args)
                self.assertEqual(code, 1)
                self.assertTrue(lines[-1].startswith("::error::"))
                self.assertIn(words, lines[-1])

    def test_a_fault_in_the_program_also_ends_with_an_error_line(self):
        with mock.patch("snow_watch.__main__.read_settings", side_effect=RuntimeError("a\nb")):
            code, lines, trace = self.start("--settings", "x")
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["::error::the program has a fault: RuntimeError: a b"])
        self.assertIn("Traceback", trace)


if __name__ == "__main__":
    unittest.main()
