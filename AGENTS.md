# Snow Watch

`SPEC.md` says what the product does. Agents change neither `SPEC.md` nor this file, nor anything in `.github`.

- **Code:** Python 3.12 or newer, standard library only, in the package `snow_watch`. Tests use `unittest` and need no network. Each test file is `tests/test_*.py`, directly in `tests`, which holds an `__init__.py`. CI does not run a test file with another name.
- **Checks:** commit, then run `bash .github/ci.sh`, and push only when it passes. CI does not have the owner's list of private terms, so only your run checks them. One PR holds one commit on the current `main`.
- **Private:** the full list of resorts is public. Which of them the owner follows is private. Never copy the settings, the issues or the logs of the private repository into this repository, its PRs or its issues, and never say which resorts the owner follows. Examples and tests use made-up choices.

## The agreement with the private repository

The private repository `snow-watch-run` holds `settings.json` and the workflow that runs this program. Agents do not change them, so this part is fixed.

The workflow starts the program from the root of this repository:

```bash
python3 -m snow_watch --settings FILE
```

`FILE` holds names from the list of resorts, and the alert amount, which may be missing:

```json
{"resorts": ["Sun Peaks", "Bromont"], "alert_cm": 15}
```

The names of the list are Blue Mountain, Mount St. Louis Moonstone, Horseshoe Resort, Calabogie Peaks, Mont Tremblant, Mont-Sainte-Anne, Le Massif de Charlevoix, Stoneham, Bromont, Mont Sutton, Whistler Blackcomb, Revelstoke, Big White, Sun Peaks, Lake Louise, Banff Sunshine, Holiday Valley, Whiteface, Jay Peak, Stowe and Killington.

| Variable | Value |
| --- | --- |
| `SNOW_MODE` | `live` or `trial` |
| `SNOW_TRIAL` | the name of the trial, or empty |
| `SNOW_AMOUNT` | the alert amount of a trial in cm, or empty |
| `SNOW_WEATHER_URL` | another address in place of `https://api.open-meteo.com`, or empty |
| `GITHUB_TOKEN`, `GITHUB_API_URL`, `GITHUB_REPOSITORY`, `GITHUB_REPOSITORY_OWNER` | for the issues of the private repository |

- The text of the page "Snow now" starts with `<!-- snow-watch page -->`. The text of an alert starts with `<!-- snow-watch alert {...} -->`, and the JSON in it holds the resorts, the averages and the time. So the alerts are also the memory of the program.
- In a trial, these marks are `<!-- snow-watch trial NAME page -->` and `<!-- snow-watch trial NAME alert {...} -->`, and each title starts with `[trial NAME]`.
- Find these issues in the list of all issues, open and closed. The search of GitHub can be late.
- The program pins the real page, with `pinIssue` of the GraphQL API. It pins no page of a trial, because GitHub pins at most three issues.
- The workflow stops a run after 20 minutes. So all forecasts share the two waits: after 1 minute, and again after 5 minutes, the program reads everything that is still missing. Each request stops after 30 seconds.
- Exit 0 means that the run is good. In each other case the last line starts with `::error::` and says why.

## Trials

An agent may start a trial of the newest `main`:

```bash
gh workflow run snow-watch.yml -R yihanzhu/snow-watch-run -f trial=NAME -f amount=1 -f weather=on
```

`weather=off` cuts it off from the weather service. NAME has only a-z, 0-9 and -. Take a new name for each check, because the old alerts are the memory of a trial. The owner gets a real notification from each trial alert, so make few. After the check, close the issues of the trial.

## The checked version

`RELEASE` holds one line: the full commit of the checked version. That commit is on `main`. Without this file the timetable runs nothing.

1. The checker does each line under Done when on `main`, except the last one.
2. A PR writes the commit that was checked into `RELEASE`, and changes no other file.
3. After the next run of the timetable, the checker does the last line.
4. When something must be corrected after that, a normal PR corrects it, and a new PR writes `RELEASE` again.
