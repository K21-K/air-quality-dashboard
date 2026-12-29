# Air Quality Index

Browse city air-quality measurements and export charts from a Tkinter desktop app.
City and country exports include a PDF, a Markdown report, and linked PNG charts.

## Requirements

- Python 3.11 or 3.12
- A Python build with Tkinter

Install the project and development tools from the repository root:

```shell
python -m pip install -e ".[dev]"
```

## Run the app

The bundled dataset and background image are included with the install. Start
the app with the bundled dataset:

```shell
python -m air_quality_index
```

Pass another CSV with the same required columns:

```shell
python -m air_quality_index --data-file ./data/air-quality.csv
```

`python DSS.py` remains available as a compatibility entry point. Both commands
open the same app. Feedback submitted in the app is appended to `feedback.txt`
in the current working directory. `air-quality-index --help` lists command
options.

## Current weather

Click **Plot Data** to open the AQI chart and load current weather for the
selected city. Weather is current context and is not time-aligned with the
historical AQI dataset. The app requires an internet connection for weather;
the AQI chart remains available if the lookup fails, and the weather panel has
a retry button. Weather data is provided by [Open-Meteo](https://open-meteo.com/).
See [DATASETS.md](DATASETS.md) for provider and attribution details.

## Export reports

Choose **Export City** for the selected city or **Export Country** for every row
in the selected country. Each export creates a PDF, a Markdown report, and an
`*_assets` folder containing the linked PNG charts. Country charts use city-name
order. Exports over 1,000 charts ask for confirmation, show progress, and can be
cancelled.

## Project layout

```text
src/air_quality_index/  data loading, Tk app, and report exports
tests/                  data, CLI, and report tests
DSS.py                  compatibility app entry point
aqi_exports.py          compatibility export imports
DATASETS.md             tracked data and asset provenance notes
```

`LICENSE` applies to the software. See [DATASETS.md](DATASETS.md) for data,
asset, and weather provider notes.

Run the checks with:

```shell
ruff check src tests
pytest
```
