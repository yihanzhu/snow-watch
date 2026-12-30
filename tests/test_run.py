"""Runs the whole program."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from snow_watch.__main__ import main


class RunTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = os.path.join(folder.name, "settings.json")
        with open(self.settings, "w", encoding="utf-8") as file:
            json.dump({"resorts": ["Bromont", "Sun Peaks"]}, file)

    def start(self, mode="live", **more):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--settings", self.settings], {"SNOW_MODE": mode, **more})
        self.lines = out.getvalue().splitlines()
        return code

    def test_a_good_run(self):
        self.assertEqual(self.start(), 0)
        self.assertEqual(self.lines[0], "Follows Bromont, Sun Peaks. The alert amount is 15 cm.")

    def test_the_exit_code_of_the_program(self):
        done = subprocess.run([sys.executable, "-m", "snow_watch", "--settings", "/nowhere"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 1)
        self.assertRegex(done.stdout.splitlines()[-1], "^::error::cannot open the settings file")

    def test_the_amount_of_the_settings_file_counts(self):
        with open(self.settings, "w", encoding="utf-8") as file:
            json.dump({"resorts": ["Bromont", "Sun Peaks"], "alert_cm": 30}, file)
        self.assertEqual(self.start(), 0)
        self.assertEqual(self.lines[0], "Follows Bromont, Sun Peaks. The alert amount is 30 cm.")

    def test_a_trial_can_have_its_own_amount(self):
        self.assertEqual(self.start(mode="trial", SNOW_TRIAL="x", SNOW_AMOUNT="5"), 0)
        self.assertEqual(self.lines[0], "Follows Bromont, Sun Peaks. The alert amount is 5.0 cm.")


if __name__ == "__main__":
    unittest.main()
