"""The ski resorts that Snow Watch knows.

A position is the midpoint of a main lift in OpenStreetMap, so it lies inside the ski
area. The base and the top are in metres above the sea, as the source names them. Where a
source also names a peak above the lifts, the top is the lower place that a lift reaches,
because that is where people ski.

The heights come from the article of each resort in the English Wikipedia, except:
- Sun Peaks: the top is the one of the Burfield Chairlift, from the resort itself
  (sunpeaksresort.com/node/120). It says that Mt. Tod, with 2,152 m, is outside the ski area.
- Big White: the top is the one of the Alpine T-Bar, from the resort itself (bigwhite.com,
  Mountain Statistics). The peak has 2,319 m.
- Mont Sutton: the French Wikipedia (400 to 860 m). The resort itself gives the same 460 m
  between base and top (montsutton.com/fiche-technique). The English article gives 968 m,
  which is the peak above the lifts.
- Whistler Blackcomb: the top is the "Highest Lift Accessed Elevation" of the resort itself
  (whistlerblackcomb.com, Mountain Info). The base is Creekside, the lower of its two bases.
- Whiteface: the top is the one that Wikipedia calls "lift-served".
- Stowe: the "Base Skiing Elevation" (1,280 ft) and the "Highest Skiing Elevation" (3,625 ft) of
  the resort itself (stowe.com, Guest Services and Mountain Info).
- Jay Peak: the resort itself (jaypeakresort.com/skiing-riding/mountain).
- Mount St. Louis Moonstone: skiresort.com. The numbers in Wikipedia do not agree with each other.
"""

from dataclasses import dataclass
from zoneinfo import ZoneInfo

# Each resort in this list keeps the time of its province or state. The resorts in British
# Columbia are all in the part that uses Pacific time.
ZONES = {
    "Ontario": "America/Toronto",
    "Quebec": "America/Toronto",
    "New York": "America/New_York",
    "Vermont": "America/New_York",
    "British Columbia": "America/Vancouver",
    "Alberta": "America/Edmonton",
}


@dataclass(frozen=True)
class Resort:
    name: str
    region: str
    latitude: float
    longitude: float
    base_m: int
    top_m: int
    report_url: str

    @property
    def middle_m(self) -> float:
        """The height halfway up, which the forecasts are for."""
        return (self.base_m + self.top_m) / 2

    @property
    def zone(self) -> ZoneInfo:
        """The local time, which decides the day that an hour of snow belongs to."""
        return ZoneInfo(ZONES[self.region])


RESORTS = {resort.name: resort for resort in (
    Resort("Blue Mountain", "Ontario", 44.4997, -80.3172, 230, 450,
           "https://www.bluemountain.ca/mountain/mountain-report"),
    Resort("Mount St. Louis Moonstone", "Ontario", 44.625, -79.6706, 215, 368,
           "https://www.mountstlouis.com/status/"),
    Resort("Horseshoe Resort", "Ontario", 44.5474, -79.6754, 312, 406,
           "https://horseshoeresort.com/ski-report-trails/"),
    Resort("Calabogie Peaks", "Ontario", 45.2691, -76.7842, 154, 386,
           "https://calabogie.com/trail-status/"),
    Resort("Mont Tremblant", "Quebec", 46.2167, -74.5686, 230, 875,
           "https://www.tremblant.ca/mountain-village/mountain-report"),
    Resort("Mont-Sainte-Anne", "Quebec", 47.0807, -70.9201, 175, 800,
           "https://mont-sainte-anne.com/en/alpine-skiing-snow-conditions/"),
    Resort("Le Massif de Charlevoix", "Quebec", 47.2785, -70.5919, 36, 806,
           "https://www.lemassif.com/en/the-mountain/winter/snow-weather-webcams"),
    Resort("Stoneham", "Quebec", 47.0295, -71.3948, 248, 593,
           "https://ski-stoneham.com/en/skiing-riding/snow-report/"),
    Resort("Bromont", "Quebec", 45.2953, -72.637, 180, 565,
           "https://www.bromontmontagne.com/en/detailed-conditions/"),
    Resort("Mont Sutton", "Quebec", 45.0931, -72.5538, 400, 860,
           "https://montsutton.com/en/conditions/"),
    Resort("Whistler Blackcomb", "British Columbia", 50.0847, -122.9492, 653, 2284,
           "https://www.whistlerblackcomb.com/the-mountain/mountain-conditions/snow-and-weather-report.aspx"),
    Resort("Revelstoke", "British Columbia", 50.9628, -118.1383, 512, 2225,
           "https://www.revelstokemountainresort.com/mountain/conditions/snow-report/"),
    Resort("Big White", "British Columbia", 49.725, -118.9356, 1508, 2285,
           "https://www.bigwhite.com/daily-snow-report"),
    Resort("Sun Peaks", "British Columbia", 50.8886, -119.9166, 1198, 2080,
           "https://www.sunpeaksresort.com/ski-ride/weather-conditions-cams/weather-snow-report"),
    Resort("Lake Louise", "Alberta", 51.448, -116.1434, 1646, 2637,
           "https://www.skilouise.com/snow-conditions/"),
    Resort("Banff Sunshine", "Alberta", 51.0775, -115.769, 1660, 2730,
           "https://www.skibanff.com/the-mountain/mountain-report/current-conditions"),
    Resort("Holiday Valley", "New York", 42.2596, -78.6762, 457, 686,
           "https://www.holidayvalley.com/snow-report/"),
    Resort("Whiteface", "New York", 44.3574, -73.8839, 372, 1337,
           "https://whiteface.com/mountain/conditions/"),
    Resort("Jay Peak", "Vermont", 44.9316, -72.516, 533, 1177,
           "https://jaypeakresort.com/skiing-riding/snow-report-maps/snow-report"),
    Resort("Stowe", "Vermont", 44.5264, -72.797, 390, 1105,
           "https://www.stowe.com/the-mountain/mountain-conditions/snow-and-weather-report.aspx"),
    Resort("Killington", "Vermont", 43.6113, -72.8111, 355, 1293,
           "https://killington.com/mountain-report"),
)}
