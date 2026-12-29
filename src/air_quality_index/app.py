"""Tkinter application for city AQI charts and report exports."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from webbrowser import open as open_url

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image, ImageTk

from .data import default_background_file, load_city_data, sort_city_rows
from .exports import ReportExportJob, build_city_figure, safe_filename_component
from .weather import CurrentWeather, OpenMeteoWeatherService
from .weather_display import format_weather_details


class AirQualityApp:
    """Own the Tk widgets and callbacks for one AQI dataset."""

    def __init__(
        self,
        root: tk.Tk,
        data: pd.DataFrame,
        export_job_factory: Callable[..., ReportExportJob] = ReportExportJob,
        weather_service: OpenMeteoWeatherService | None = None,
    ) -> None:
        self.root = root
        self.data = data
        self.export_job_factory = export_job_factory
        self.weather_service = (
            weather_service if weather_service is not None else OpenMeteoWeatherService()
        )
        self.feedback_file = Path.cwd() / "feedback.txt"
        self._build_window()

    def _build_window(self) -> None:
        self.root.title("Air Quality Metrics")
        self.root.state("zoomed")
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        with Image.open(default_background_file()) as background:
            resized_background = background.resize(
                (screen_width, screen_height),
                Image.Resampling.LANCZOS,
            )
        self.background_photo = ImageTk.PhotoImage(resized_background)

        canvas = tk.Canvas(self.root, width=screen_width, height=screen_height)
        canvas.pack(fill="both", expand=True)
        canvas.create_image(0, 0, image=self.background_photo, anchor="nw")

        self.custom_font = tkfont.Font(family="Arial", size=14)
        frame = tk.Frame(canvas, bg="light blue")
        canvas.create_window(
            screen_width // 2,
            screen_height // 2,
            window=frame,
            anchor="c",
        )

        tk.Label(frame, text="Select Country:", font=self.custom_font, bg="light blue").grid(
            row=0, column=0, padx=10, pady=10
        )
        self.country_combobox = ttk.Combobox(frame, font=self.custom_font)
        self.country_combobox["values"] = sorted(self.data["country_name"].unique())
        self.country_combobox.grid(row=0, column=1, padx=10, pady=10)
        self.country_combobox.bind("<<ComboboxSelected>>", self.update_cities)

        tk.Label(frame, text="Select City:", font=self.custom_font, bg="light blue").grid(
            row=1, column=0, padx=10, pady=10
        )
        self.city_combobox = ttk.Combobox(frame, font=self.custom_font)
        self.city_combobox.grid(row=1, column=1, padx=10, pady=10)

        plot_button = tk.Button(
            frame,
            text="Plot Data",
            command=self.plot_data_for_city,
            font=self.custom_font,
            bg="light blue",
        )
        plot_button.grid(row=2, column=0, columnspan=2, pady=10)

        self.export_city_button = tk.Button(
            frame,
            text="Export City",
            command=lambda: self.start_report_export("city"),
            font=self.custom_font,
            bg="light blue",
        )
        self.export_city_button.grid(row=3, column=0, padx=10, pady=10)

        self.export_country_button = tk.Button(
            frame,
            text="Export Country",
            command=lambda: self.start_report_export("country"),
            font=self.custom_font,
            bg="light blue",
        )
        self.export_country_button.grid(row=3, column=1, padx=10, pady=10)

        feedback_button = tk.Button(
            frame,
            text="Provide Feedback",
            command=self.open_feedback_dialog,
            font=self.custom_font,
            bg="light blue",
        )
        feedback_button.grid(row=4, column=0, columnspan=2, pady=10)

    def update_cities(self, *_args: object) -> None:
        selected_country = self.country_combobox.get()
        cities = sorted(
            self.data.loc[
                self.data["country_name"] == selected_country,
                "city_name",
            ].unique(),
            key=str.casefold,
        )
        self.city_combobox["values"] = cities
        self.city_combobox.set("")

    def _selected_city_rows(self) -> pd.DataFrame | None:
        selected_country = self.country_combobox.get().strip()
        city_name = self.city_combobox.get().strip()
        if not selected_country:
            messagebox.showwarning("Select a country", "Please select a country first.")
            return None
        if not city_name:
            messagebox.showwarning("Select a city", "Please select a city first.")
            return None

        rows = self.data[
            (self.data["country_name"] == selected_country)
            & (self.data["city_name"].str.casefold() == city_name.casefold())
        ]
        if rows.empty:
            messagebox.showerror(
                "City not found",
                "The selected city was not found in this country.",
            )
            return None
        return rows

    def plot_data_for_city(self) -> None:
        rows = self._selected_city_rows()
        if rows is None:
            return

        city_name = self.city_combobox.get().strip()
        figure = build_city_figure(rows.iloc[0])
        chart_window = tk.Toplevel(self.root)
        chart_window.title(f"Air Quality Metrics — {city_name}")
        chart_window.geometry("1400x850")
        content = ttk.Frame(chart_window, padding=12)
        content.pack(fill="both", expand=True)

        chart_canvas = FigureCanvasTkAgg(figure, master=content)
        chart_canvas.draw()
        chart_canvas.get_tk_widget().pack(side="left", fill="both", expand=True)

        weather_panel = ttk.LabelFrame(content, text="Current weather", padding=16)
        weather_panel.pack(side="right", fill="y", padx=(14, 0))
        weather_status = tk.StringVar(master=chart_window, value="Loading current weather…")
        weather_details = tk.StringVar(master=chart_window, value="")
        ttk.Label(
            weather_panel,
            textvariable=weather_status,
            wraplength=250,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))
        ttk.Label(
            weather_panel,
            textvariable=weather_details,
            wraplength=250,
            justify="left",
        ).pack(anchor="w")
        retry_button = ttk.Button(weather_panel, text="Retry")
        retry_button.pack(anchor="w", pady=(14, 12))
        retry_button.state(["disabled"])
        attribution = tk.Label(
            weather_panel,
            text="Weather data by Open-Meteo.com",
            fg="#145ea8",
            cursor="hand2",
            font=("TkDefaultFont", 9, "underline"),
        )
        attribution.pack(anchor="w", side="bottom")
        attribution.bind("<Button-1>", lambda _event: open_url("https://open-meteo.com/"))

        def load_weather() -> None:
            weather_status.set("Loading current weather…")
            weather_details.set("")
            retry_button.state(["disabled"])
            result_queue: Queue[tuple[CurrentWeather | None, Exception | None]] = Queue(maxsize=1)

            def request_weather() -> None:
                try:
                    weather = self.weather_service.get_current(
                        city_name,
                        str(rows.iloc[0]["country_name"]),
                    )
                    result_queue.put((weather, None))
                except Exception as error:
                    result_queue.put((None, error))

            Thread(target=request_weather, daemon=True).start()

            def receive_weather() -> None:
                try:
                    current_weather, error = result_queue.get_nowait()
                except Empty:
                    try:
                        if chart_window.winfo_exists():
                            self.root.after(100, receive_weather)
                    except tk.TclError:
                        return
                    return

                try:
                    if not chart_window.winfo_exists():
                        return
                except tk.TclError:
                    return

                if error is not None or current_weather is None:
                    weather_status.set("Weather is unavailable.")
                    weather_details.set(str(error or "The weather service returned no conditions."))
                    retry_button.state(["!disabled"])
                    return

                weather_status.set(f"{current_weather.city_name}, {current_weather.country_name}")
                weather_details.set(format_weather_details(current_weather))
                retry_button.state(["disabled"])

            self.root.after(100, receive_weather)

        retry_button.configure(command=load_weather)
        load_weather()
        chart_window.protocol("WM_DELETE_WINDOW", lambda: self.close_chart(chart_window, figure))

    @staticmethod
    def close_chart(chart_window: tk.Toplevel, figure: Figure) -> None:
        figure.clear()
        chart_window.destroy()

    def start_report_export(self, scope: str) -> None:
        if scope == "city":
            rows = self._selected_city_rows()
            if rows is None:
                return
            selected_country = self.country_combobox.get().strip()
            city_name = self.city_combobox.get().strip()
            default_name = (
                f"{safe_filename_component(selected_country)}_"
                f"{safe_filename_component(city_name)}_air_quality"
            )
            title = "Export city report"
        elif scope == "country":
            selected_country = self.country_combobox.get().strip()
            if not selected_country:
                messagebox.showwarning("Select a country", "Please select a country first.")
                return
            rows = self.data[self.data["country_name"] == selected_country]
            if rows.empty:
                messagebox.showinfo("No city data", "There are no city records for this country.")
                return
            default_name = f"{safe_filename_component(selected_country)}_air_quality"
            title = "Export country report"
        else:
            raise ValueError(f"Unsupported export scope: {scope}")

        rows = sort_city_rows(rows)
        if (
            scope == "country"
            and len(rows) > 1000
            and not messagebox.askyesno(
                "Large country export",
                f"This export will create {len(rows):,} charts and may take a while. Continue?",
            )
        ):
            return

        selected_path = filedialog.asksaveasfilename(
            parent=self.root,
            title=title,
            initialfile=f"{default_name}.pdf",
            defaultextension=".pdf",
            filetypes=(("PDF report", "*.pdf"),),
        )
        if not selected_path:
            return

        output_base = Path(selected_path).expanduser().with_suffix("")
        targets = (
            Path(f"{output_base}.pdf"),
            Path(f"{output_base}.md"),
            output_base.parent / f"{output_base.name}_assets",
        )
        conflicts = [str(target) for target in targets if target.exists()]
        if conflicts and not messagebox.askyesno(
            "Replace existing export?",
            "One or more matching output files already exist. "
            "Replace the PDF, Markdown file, and chart folder?",
        ):
            return

        try:
            job = self.export_job_factory(rows.to_dict(orient="records"), output_base)
        except Exception as error:
            messagebox.showerror("Export failed", f"Could not start the export:\n{error}")
            return

        progress_window = tk.Toplevel(self.root)
        progress_window.title("Creating reports")
        progress_window.transient(self.root)
        progress_window.resizable(False, False)
        progress_window.grab_set()
        progress_text = tk.StringVar(
            master=progress_window,
            value=f"Preparing {job.total:,} chart(s)…",
        )
        tk.Label(progress_window, textvariable=progress_text, padx=20, pady=12).pack(fill="x")
        progress = ttk.Progressbar(
            progress_window,
            maximum=job.total,
            length=360,
            mode="determinate",
        )
        progress.pack(padx=20, pady=(0, 12))
        cancel_requested = {"value": False}
        cancel_button = ttk.Button(progress_window, text="Cancel")
        cancel_button.pack(pady=(0, 16))

        def request_cancel() -> None:
            cancel_requested["value"] = True
            progress_text.set("Cancelling and removing staged output…")
            cancel_button.configure(state="disabled")

        cancel_button.configure(command=request_cancel)
        progress_window.protocol("WM_DELETE_WINDOW", request_cancel)

        def export_next() -> None:
            if cancel_requested["value"]:
                job.cancel()
                progress_window.destroy()
                messagebox.showinfo("Export cancelled", "No report files were saved.")
                return
            try:
                more_charts = job.export_next()
                progress.configure(value=job.completed)
                progress_text.set(f"Creating chart {job.completed:,} of {job.total:,}…")
                if more_charts:
                    self.root.after(1, export_next)
                    return
                output_paths = job.finish()
                progress_window.destroy()
                messagebox.showinfo(
                    "Export complete",
                    "Created:\n" + "\n".join(str(path) for path in output_paths),
                )
            except Exception as error:
                job.cancel()
                progress_window.destroy()
                messagebox.showerror(
                    "Export failed",
                    f"The reports could not be created:\n{error}",
                )

        self.root.after(1, export_next)

    def open_feedback_dialog(self) -> None:
        feedback_dialog = tk.Toplevel(self.root)
        feedback_dialog.title("Feedback")
        feedback_dialog.configure(bg="light blue")
        feedback_dialog.geometry("400x300")
        tk.Label(
            feedback_dialog,
            text="Please provide your feedback:",
            font=self.custom_font,
            bg="light blue",
        ).pack(pady=10)
        feedback_text = tk.Text(feedback_dialog, width=40, height=10, font=self.custom_font)
        feedback_text.pack(pady=10)

        def submit_feedback() -> None:
            feedback = feedback_text.get("1.0", tk.END).strip()
            if not feedback:
                messagebox.showwarning(
                    "Feedback",
                    "Please enter your feedback before submitting.",
                )
                return
            with self.feedback_file.open("a", encoding="utf-8") as file:
                file.write(feedback + "\n")
            messagebox.showinfo("Feedback", "Thank you for your feedback!")
            feedback_dialog.destroy()

        submit_button = tk.Button(
            feedback_dialog,
            text="Submit",
            command=submit_feedback,
            font=self.custom_font,
            bg="light blue",
        )
        submit_button.pack(pady=10)


def launch(data_file: str | Path | None = None) -> None:
    """Load city data and run the desktop application."""
    data = load_city_data(data_file)
    root = tk.Tk()
    AirQualityApp(root, data)
    root.mainloop()
