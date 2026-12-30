import unittest
from collections import Counter
from datetime import datetime, timezone

from snow_watch.resorts import RESORTS

NAMES = [
    "Blue Mountain", "Mount St. Louis Moonstone", "Horseshoe Resort", "Calabogie Peaks",
    "Mont Tremblant", "Mont-Sainte-Anne", "Le Massif de Charlevoix", "Stoneham", "Bromont",
    "Mont Sutton", "Whistler Blackcomb", "Revelstoke", "Big White", "Sun Peaks", "Lake Louise",
    "Banff Sunshine", "Holiday Valley", "Whiteface", "Jay Peak", "Stowe", "Killington",
]

# A box around the ski resorts of each province or state: south, north, west, east.
BOXES = {
    "Ontario": (44.0, 45.5, -81.0, -76.0),
    "Quebec": (45.0, 47.5, -75.0, -70.0),
    "British Columbia": (49.0, 51.5, -123.5, -117.0),
    "Alberta": (51.0, 51.6, -116.4, -115.5),
    "New York": (42.0, 44.6, -79.0, -73.6),
    "Vermont": (43.0, 45.02, -73.2, -72.0),
}


class ResortsTest(unittest.TestCase):
    def test_holds_the_names_that_the_settings_use(self):
        self.assertEqual(list(RESORTS), NAMES)
        for name, resort in RESORTS.items():
            self.assertEqual(resort.name, name)

    def test_number_of_resorts_in_each_region(self):
        self.assertEqual(Counter(resort.region for resort in RESORTS.values()), {
            "Ontario": 4, "Quebec": 6, "British Columbia": 4, "Alberta": 2, "New York": 2, "Vermont": 3})

    def test_positions_lie_in_their_region_and_differ(self):
        for resort in RESORTS.values():
            south, north, west, east = BOXES[resort.region]
            with self.subTest(resort.name):
                self.assertTrue(south < resort.latitude < north)
                self.assertTrue(west < resort.longitude < east)
        self.assertEqual(len({(r.latitude, r.longitude) for r in RESORTS.values()}), len(RESORTS))

    def test_the_top_is_above_the_base(self):
        for resort in RESORTS.values():
            with self.subTest(resort.name):
                self.assertTrue(0 < resort.base_m < resort.top_m < 3000)

    def test_the_middle_is_halfway_up(self):
        self.assertEqual(RESORTS["Holiday Valley"].middle_m, (457 + 686) / 2)

    def test_each_resort_has_its_own_link(self):
        links = {resort.report_url for resort in RESORTS.values()}
        self.assertEqual(len(links), len(RESORTS))
        for link in links:
            self.assertRegex(link, r"^https://[a-z.-]+/\S+$")

    def test_local_time(self):
        # In winter and in summer time.
        for month, east, pacific, mountain in ((1, 7, 4, 5), (4, 8, 5, 6)):
            noon = datetime(2026, month, 15, 12, tzinfo=timezone.utc)
            hours = {resort.region: noon.astimezone(resort.zone).hour for resort in RESORTS.values()}
            self.assertEqual(hours, {"Ontario": east, "Quebec": east, "New York": east, "Vermont": east,
                                     "British Columbia": pacific, "Alberta": mountain})


if __name__ == "__main__":
    unittest.main()
