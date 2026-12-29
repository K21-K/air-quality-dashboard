from pathlib import Path

import pandas as pd
import pytest

from air_quality_index import (
    default_background_file,
    default_data_file,
    load_city_data,
    sort_city_rows,
)


def test_default_assets_are_available():
    assert default_data_file().is_file()
    assert default_background_file().is_file()
    assert not load_city_data().empty


def test_load_city_data_trims_headers_and_coerces_numeric_values(tmp_path):
    csv_path = tmp_path / "air_quality.csv"
    csv_path.write_text(
        "country_name , city_name , aqi_value , co_aqi_value\t, "
        "ozone_aqi_value , no2_aqi_value , pm2.5_aqi_value\n"
        "Example,Harbor,42,3,4,5,6\n"
        "Example,Hill,invalid,1,2,3,4\n",
        encoding="utf-8",
    )

    data = load_city_data(csv_path)

    assert data.columns.tolist() == [
        "country_name",
        "city_name",
        "aqi_value",
        "co_aqi_value",
        "ozone_aqi_value",
        "no2_aqi_value",
        "pm2.5_aqi_value",
    ]
    assert data["country_name"].tolist() == ["Example", "Example"]
    assert data.loc[0, "aqi_value"] == 42
    assert pd.isna(data.loc[1, "aqi_value"])


def test_load_city_data_reports_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError, match="AQI data file not found"):
        load_city_data(tmp_path / "missing.csv")


def test_load_city_data_reports_missing_columns(tmp_path):
    csv_path = tmp_path / "incomplete.csv"
    csv_path.write_text("country_name,city_name\nExample,Harbor\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required columns"):
        load_city_data(csv_path)


def test_sort_city_rows_uses_case_insensitive_city_order_without_mutating_input():
    rows = pd.DataFrame(
        [
            {"city_name": "zulu"},
            {"city_name": "Alpha"},
            {"city_name": "bravo"},
        ]
    )

    sorted_rows = sort_city_rows(rows)

    assert sorted_rows["city_name"].tolist() == ["Alpha", "bravo", "zulu"]
    assert rows["city_name"].tolist() == ["zulu", "Alpha", "bravo"]


def test_data_file_argument_accepts_path_objects(tmp_path):
    csv_path = tmp_path / "valid.csv"
    csv_path.write_text(
        "country_name,city_name,aqi_value,co_aqi_value,ozone_aqi_value,no2_aqi_value,pm2.5_aqi_value\n"
        "Example,Harbor,42,3,4,5,6\n",
        encoding="utf-8",
    )

    assert load_city_data(Path(csv_path)).shape == (1, 7)
