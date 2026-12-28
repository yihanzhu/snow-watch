# Spec: Snow Watch, version 1

It tells one person when a lot of snow is coming to the ski resorts that they follow, early enough to plan a trip.

## Does

1. Holds a list of 21 ski resorts in Ontario, Quebec, British Columbia, Alberta, New York and Vermont, each with its position, the height of its base and top, and the link to its own snow report.
2. Reads a settings file with the resorts to follow and the alert amount. The amount is 15 cm when the file names none. A mistake in the file stops the run with a message that names the mistake.
3. Reads three weather forecasts (GFS, GEM and ECMWF, through Open-Meteo) for halfway up each followed resort, for the 72 hours after the run starts. When one cannot be read or has a gap, it tries again after 1 minute and after 5 minutes.
4. Works out the new snow of each forecast: a millimetre of water that falls at 1 °C or colder is 1.2 cm of snow, and warmer water is rain. Gives the average, the lowest and the highest of the three. The day with the most snow and the rain come from the average.
5. Keeps one page up to date, the pinned issue "Snow now": all followed resorts, most snow first, with new snow, lowest to highest, best day and rain, and the time of the update. Each name links to the snow report. Opens the page again when it was closed, and makes a new one when it is gone.
6. Sends an alert when the average of a followed resort reaches the alert amount. The title names the resort with the most snow, the amount and its best day. The body is the table with only the resorts that reach the amount. The alert is assigned to the owner of the repository, so that GitHub notifies them.
7. Stays quiet on the day of an alert and on the next two days, in Toronto time. The exception is an average that is 10 cm or more above the highest average in that alert.
8. Ends as a failed run when a forecast still cannot be read. It then sends no alert and leaves "Snow now" as it was.
9. Can run as a trial with its own name, alert amount and weather address. A trial has its own page and alerts, and changes no real ones.

## Leaves out

- Snow that already fell, and the depth on the ground. No free source measures them at these resorts.
- Lifts, wind, roads, tickets, and advice to go or to stay.
- A website, an app, and alerts for other people.
- Days after the third, because forecasts are too weak there.

## Done when

- Each position lies inside its ski area, and each base and top agrees with a public source.
- A settings file with an unknown resort, and one with an amount of 0, each stop the run and name the mistake.
- A trial "Snow now" shows all followed resorts. For one resort, a calculation by hand from the hourly water and temperature in the log of that run gives the same numbers.
- A trial with an amount below today's forecast makes one alert, assigned to the owner. After somebody closes the page of that trial, a second run of it makes no alert and opens the page again.
- With saved forecasts, an average of 20 cm gives an alert. The next day, 25 cm gives none and 30 cm gives one. Three days after the last alert, 20 cm gives one.
- A trial with the weather service cut off fails, makes no alert, and leaves the page of that trial as it was.
- The timetable ran the checked version by itself at least once, and "Snow now" shows it.

## How to open it

Open the private repository `snow-watch-run` on GitHub. "Snow now" is the pinned issue. An alert is a new issue, and comes as a GitHub notification. To change the resorts or the amount, change `settings.json` there.

## Choices

- Alerts go through GitHub, because that needs no new account and no key.
- The code is public. The followed resorts, "Snow now" and the alerts are in the private repository, which belongs to this product. Its timetable starts the program every six hours, at 0:17, 6:17, 12:17 and 18:17 Toronto time, from November to April. GitHub is often some hours late with a timetable, so four runs a day keep the numbers fresh. Its files are complete before the work starts, and agents change none of them.
- The timetable runs only the checked version, which the file `RELEASE` names by its commit. The change that writes this file is the last one of a version. Until then the timetable runs nothing.
- All numbers are forecasts. The page and each alert say so, and link to Open-Meteo, which is free for use that earns no money.
- Forecasts are wrong at times. With the snow that eastern weather stations measured from December 2024 to March 2025, these rules, used once a day, gave 6 to 8 alerts a month for 5 to 10 places. Four runs a day can give some more. For 3 of 4 storms of 25 cm or more, they named a good place by the morning of the day with the most snow, and for 3 of 5 on an earlier day. About 1 of 7 named places got less than half of the alert amount.

Budget: 30 PRs and 7 days.
