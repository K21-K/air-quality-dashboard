"""Load and normalize the project's air-quality CSV data."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

CHART_COLUMNS = (
    "country_name",
    "city_name",
    "aqi_value",
    "co_aqi_value",
    "ozone_aqi_value",
    "no2_aqi_value",
    "pm2.5_aqi_value",
)
NUMERIC_COLUMNS = (
    "aqi_value",
    "co_aqi_value",
    "ozone_aqi_value",
    "no2_aqi_value",
    "pm2.5_aqi_value",
)


def default_data_file() -> Path:
    """Return the CSV bundled with the application."""
    return Path(__file__).resolve().parent / "assets" / "global_air_pollution_data.csv"


def default_background_file() -> Path:
    """Return the background image bundled with the application."""
    return Path(__file__).resolve().parent / "assets" / "background.png"


def load_city_data(path: str | Path | None = None) -> pd.DataFrame:
    """Read city AQI records and normalize headers and chart values."""
    data_path = Path(path).expanduser() if path is not None else default_data_file()
    if not data_path.is_file():
        raise FileNotFoundError(f"AQI data file not found: {data_path}")

    data = pd.read_csv(data_path)
    data.columns = [str(column).strip() for column in data.columns]
    missing_columns = sorted(set(CHART_COLUMNS) - set(data.columns))
    if missing_columns:
        raise ValueError(f"AQI data file is missing required columns: {', '.join(missing_columns)}")
    if data.empty:
        raise ValueError(f"AQI data file has no city records: {data_path}")

    data["country_name"] = data["country_name"].astype(str)
    data["city_name"] = data["city_name"].astype(str)
    for column in NUMERIC_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    return data


def sort_city_rows(rows: pd.DataFrame) -> pd.DataFrame:
    """Return city records sorted without changing the supplied frame."""
    return rows.sort_values("city_name", key=lambda values: values.astype(str).str.casefold())
