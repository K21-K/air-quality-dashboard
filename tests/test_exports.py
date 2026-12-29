from urllib.parse import unquote

import pandas as pd
import pytest
from pypdf import PdfReader

from air_quality_index import ReportExportJob, build_city_figure, sort_city_rows


def _city(name, aqi):
    return {
        "country_name": "Exampleland",
        "city_name": name,
        "aqi_value": aqi,
        "co_aqi_value": 4,
        "ozone_aqi_value": 8,
        "no2_aqi_value": 2,
        "pm2.5_aqi_value": 11,
    }


def _export(rows, output_base):
    job = ReportExportJob(rows, output_base)
    while job.export_next():
        pass
    return job.finish()


def test_build_city_figure_keeps_the_aqi_metrics_and_title():
    figure = build_city_figure(_city("Harbor", 42))

    assert figure.axes[0].get_title() == "Air Quality Metrics for Harbor"
    assert [label.get_text() for label in figure.axes[0].get_xticklabels()] == [
        "AQI",
        "CO AQI",
        "Ozone AQI",
        "NO2 AQI",
        "PM2.5 AQI",
    ]
    figure.clear()


def test_city_export_writes_one_pdf_page_markdown_link_and_png(tmp_path):
    pdf_path, markdown_path, assets_path = _export([_city("Harbor", 42)], tmp_path / "city")
    markdown = markdown_path.read_text(encoding="utf-8")
    image_link = unquote(markdown.split("](", 1)[1].split(")", 1)[0])

    assert len(PdfReader(pdf_path).pages) == 1
    assert "## Harbor — Exampleland" in markdown
    assert (tmp_path / image_link).is_file()
    assert len(list(assets_path.glob("*.png"))) == 1


def test_country_export_keeps_city_order_in_pdf_markdown_and_images(tmp_path):
    rows = sort_city_rows(
        pd.DataFrame([_city("zulu", 70), _city("Alpha", 30), _city("bravo", 50)])
    ).to_dict(orient="records")

    pdf_path, markdown_path, assets_path = _export(rows, tmp_path / "country")
    markdown = markdown_path.read_text(encoding="utf-8")
    links = [
        unquote(line.split("](", 1)[1].split(")", 1)[0])
        for line in markdown.splitlines()
        if line.startswith("![")
    ]
    headings = [
        line.removeprefix("## ").split(" — ", 1)[0]
        for line in markdown.splitlines()
        if line.startswith("## ")
    ]

    assert len(PdfReader(pdf_path).pages) == 3
    assert headings == ["Alpha", "bravo", "zulu"]
    assert len(links) == 3
    assert all((tmp_path / link).is_file() for link in links)
    assert len(list(assets_path.glob("*.png"))) == 3


def test_cancel_discards_staged_files(tmp_path):
    output_base = tmp_path / "cancelled"
    job = ReportExportJob([_city("Harbor", 42), _city("Hill", 51)], output_base)

    assert job.export_next()
    job.cancel()

    assert not output_base.with_suffix(".pdf").exists()
    assert not output_base.with_suffix(".md").exists()
    assert not (tmp_path / "cancelled_assets").exists()
    assert not job.stage_dir.exists()


def test_export_error_can_be_cancelled_without_publishing_files(tmp_path):
    output_base = tmp_path / "broken"
    job = ReportExportJob([{"country_name": "Exampleland", "city_name": "Harbor"}], output_base)
    try:
        with pytest.raises(KeyError):
            job.export_next()
    finally:
        job.cancel()

    assert not output_base.with_suffix(".pdf").exists()
    assert not output_base.with_suffix(".md").exists()
    assert not (tmp_path / "broken_assets").exists()


def test_finish_rejects_incomplete_exports(tmp_path):
    job = ReportExportJob([_city("Harbor", 42), _city("Hill", 51)], tmp_path / "incomplete")
    try:
        with pytest.raises(RuntimeError, match="not complete"):
            job.finish()
    finally:
        job.cancel()
