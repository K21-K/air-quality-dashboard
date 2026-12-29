"""Chart and report export helpers for the Air Quality Index app."""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TextIO
from urllib.parse import quote

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

METRICS = (
    "aqi_value",
    "co_aqi_value",
    "ozone_aqi_value",
    "no2_aqi_value",
    "pm2.5_aqi_value",
)
METRIC_NAMES = ("AQI", "CO AQI", "Ozone AQI", "NO2 AQI", "PM2.5 AQI")


def safe_filename_component(value: object) -> str:
    """Replace characters Windows does not allow in a filename component."""
    invalid = set('<>:"/\\|?*')
    cleaned = "".join("_" if char in invalid or ord(char) < 32 else char for char in str(value))
    return cleaned.strip(" .") or "air_quality"


def build_city_figure(city_row: Mapping[str, Any]) -> Figure:
    """Build the same bar chart used by the app, without opening a window."""
    values = [city_row[metric] for metric in METRICS]
    aqi = city_row["aqi_value"]
    air_quality = "Good" if aqi <= 50 else "Not Good"
    highest_pollutant = METRIC_NAMES[max(range(len(values)), key=lambda i: values[i])]

    figure = Figure(figsize=(10, 6))
    FigureCanvasAgg(figure)
    axis = figure.add_subplot(111)
    axis.bar(METRIC_NAMES, values, color="skyblue")
    axis.set_xlabel("Metrics")
    axis.set_ylabel("Values")
    city_name = str(city_row["city_name"])
    axis.set_title(f"Air Quality Metrics for {city_name}")
    axis.text(
        0.5,
        -0.4,
        f"Air Quality: {air_quality}",
        ha="center",
        fontsize=12,
        color="red",
        transform=axis.transAxes,
    )
    axis.text(
        0.5,
        -0.15,
        f"Highest Pollutant: {highest_pollutant}",
        ha="center",
        fontsize=12,
        color="red",
        transform=axis.transAxes,
    )
    figure.tight_layout()
    return figure


class ReportExportJob:
    """Incrementally write a PDF and Markdown report into a staging folder."""

    def __init__(
        self,
        rows: Sequence[Mapping[str, Any]],
        output_base: str | Path,
    ) -> None:
        self.rows = list(rows)
        if not self.rows:
            raise ValueError("There are no city records to export.")

        self.output_base = Path(output_base).expanduser().resolve()
        self.output_base.parent.mkdir(parents=True, exist_ok=True)
        self.stage_dir = Path(
            tempfile.mkdtemp(prefix=".aqi-export-", dir=str(self.output_base.parent))
        )
        self.pdf_stage = self.stage_dir / "report.pdf"
        self.markdown_stage = self.stage_dir / "report.md"
        self.assets_name = f"{self.output_base.name}_assets"
        self.assets_stage = self.stage_dir / self.assets_name
        self.pdf: PdfPages | None = None
        self.markdown: TextIO | None = None
        self.completed = 0
        self._closed = False
        try:
            self.assets_stage.mkdir()
            self.markdown = self.markdown_stage.open("w", encoding="utf-8", newline="\n")
            self.markdown.write("# Air Quality Report\n\n")
            self.markdown.write(f"Charts: {len(self.rows)}\n\n")
        except Exception:
            self.cancel()
            raise

    @property
    def total(self) -> int:
        return len(self.rows)

    def export_next(self) -> bool:
        """Write one city chart and return whether more charts remain."""
        if self._closed:
            raise RuntimeError("This export job is already closed.")
        if self.completed >= self.total:
            return False

        row = self.rows[self.completed]
        if self.markdown is None:
            raise RuntimeError("This export job is already closed.")
        city_name = str(row["city_name"])
        country_name = str(row["country_name"])
        image_name = f"{self.completed + 1:04d}.png"
        figure = build_city_figure(row)
        try:
            if self.pdf is None:
                self.pdf = PdfPages(str(self.pdf_stage))
            self.pdf.savefig(figure)
            figure.savefig(self.assets_stage / image_name, format="png", dpi=150)
        finally:
            figure.clear()

        safe_city_name = city_name.replace("\n", " ").replace("\r", " ")
        safe_country_name = country_name.replace("\n", " ").replace("\r", " ")
        self.markdown.write(f"## {safe_city_name} — {safe_country_name}\n\n")
        relative_image = quote(f"{self.assets_name}/{image_name}")
        self.markdown.write(f"![Air quality chart for {safe_city_name}]({relative_image})\n\n")
        self.markdown.flush()
        self.completed += 1
        return self.completed < self.total

    def finish(self) -> tuple[Path, Path, Path]:
        """Close staged files and publish all three outputs, rolling back on error."""
        if self._closed:
            raise RuntimeError("This export job is already closed.")
        if self.completed != self.total:
            raise RuntimeError("The export is not complete yet.")
        try:
            self._close_files()
        except Exception:
            shutil.rmtree(self.stage_dir, ignore_errors=True)
            raise

        pdf_target = Path(f"{self.output_base}.pdf")
        markdown_target = Path(f"{self.output_base}.md")
        assets_target = self.output_base.parent / self.assets_name
        staged = [
            (self.pdf_stage, pdf_target),
            (self.markdown_stage, markdown_target),
            (self.assets_stage, assets_target),
        ]
        backups: list[tuple[Path, Path]] = []
        installed: list[Path] = []
        try:
            for index, (_, target) in enumerate(staged):
                if target.exists():
                    backup = self.stage_dir / f"backup-{index}"
                    os.replace(target, backup)
                    backups.append((backup, target))
            for source, target in staged:
                os.replace(source, target)
                installed.append(target)
        except Exception:
            for target in reversed(installed):
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=True)
                else:
                    try:
                        target.unlink(missing_ok=True)
                    except OSError:
                        pass
            for backup, target in reversed(backups):
                if backup.exists():
                    os.replace(backup, target)
            self.cancel()
            raise

        self._closed = True
        shutil.rmtree(self.stage_dir, ignore_errors=True)
        return pdf_target, markdown_target, assets_target

    def cancel(self) -> None:
        """Discard staged files without publishing partial outputs."""
        try:
            self._close_files()
        finally:
            shutil.rmtree(self.stage_dir, ignore_errors=True)

    def _close_files(self) -> None:
        if self._closed:
            return
        self._closed = True
        close_errors: list[Exception] = []
        for attribute in ("pdf", "markdown"):
            handle = getattr(self, attribute)
            setattr(self, attribute, None)
            if handle is not None:
                try:
                    handle.close()
                except Exception as error:
                    close_errors.append(error)
        if close_errors:
            raise close_errors[0]
