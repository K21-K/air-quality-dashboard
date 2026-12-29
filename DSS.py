import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, KFold, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
from tkinter import ttk
from PIL import Image, ImageTk  
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from pathlib import Path

from aqi_exports import ReportExportJob, build_city_figure, safe_filename_component


np.random.seed(42)

project_dir = Path(__file__).resolve().parent
data = pd.read_csv(project_dir / 'global_air_pollution_data.csv')
data.columns = [col.strip() for col in data.columns]  

data['country_name'] = data['country_name'].astype(str)

numeric_columns = ['aqi_value', 'co_aqi_value', 'ozone_aqi_value', 'no2_aqi_value', 'pm2.5_aqi_value']
for col in numeric_columns:
    data[col] = pd.to_numeric(data[col], errors='coerce')

features = ['city_name', 'aqi_value', 'aqi_category', 'co_aqi_value', 'ozone_aqi_value', 'no2_aqi_value', 'pm2.5_aqi_value']
X = data[features].copy()
y = data['country_name']

for col in X.select_dtypes(include=['object']).columns:
    le = LabelEncoder()
    X[col] = le.fit_transform(X[col])

if y.dtype == 'object':
    le = LabelEncoder()
    y = le.fit_transform(y)

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_test = scaler.transform(X_test)

models = {
    'RandomForest': RandomForestClassifier(random_state=42),
    'LogisticRegression': LogisticRegression(random_state=42, max_iter=1000),
    'SVM': SVC(random_state=42)
}

fitted_models = {name: model.fit(X_train, y_train) for name, model in models.items()}

def evaluate_model(model, X_test, y_test):
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred, average='weighted', zero_division=0)
    recall = recall_score(y_test, y_pred, average='weighted', zero_division=0)
    f1 = f1_score(y_test, y_pred, average='weighted', zero_division=0)
    cm = confusion_matrix(y_test, y_pred)
    return accuracy, precision, recall, f1, cm

evaluation_results = {}
for model_name, model in fitted_models.items():
    accuracy, precision, recall, f1, cm = evaluate_model(model, X_test, y_test)
    evaluation_results[model_name] = {
        'accuracy': accuracy,
        'precision': precision,
        'recall': recall,
        'f1': f1
    }

def update_cities(*args):
    selected_country = country_combobox.get()
    cities = sorted(data[data['country_name'] == selected_country]['city_name'].unique())
    city_combobox['values'] = cities
    city_combobox.set('')

def plot_data_for_city():
    selected_country = country_combobox.get().strip()
    city_name = city_combobox.get().strip()
    if not selected_country:
        messagebox.showwarning("Select a country", "Please select a country first.")
        return
    if not city_name:
        messagebox.showwarning("Select a city", "Please select a city first.")
        return

    city_data = data[
        (data['country_name'] == selected_country)
        & (data['city_name'].str.lower() == city_name.lower())
    ]
    if city_data.empty:
        messagebox.showerror("City not found", "The selected city was not found in this country.")
        return

    figure = build_city_figure(city_data.iloc[0])
    chart_window = tk.Toplevel(root)
    chart_window.title(f"Air Quality Metrics — {city_name}")
    chart_canvas = FigureCanvasTkAgg(figure, master=chart_window)
    chart_canvas.draw()
    chart_canvas.get_tk_widget().pack(fill="both", expand=True)
    chart_window.protocol("WM_DELETE_WINDOW", lambda: close_chart(chart_window, figure))

def close_chart(chart_window, figure):
    figure.clear()
    chart_window.destroy()

def start_report_export(scope):
    if scope == "city":
        selected_country = country_combobox.get().strip()
        city_name = city_combobox.get().strip()
        if not selected_country:
            messagebox.showwarning("Select a country", "Please select a country first.")
            return
        if not city_name:
            messagebox.showwarning("Select a city", "Please select a city first.")
            return
        rows = data[
            (data['country_name'] == selected_country)
            & (data['city_name'].str.lower() == city_name.lower())
        ]
        if rows.empty:
            messagebox.showerror("City not found", "The selected city was not found in this country.")
            return
        rows = rows.sort_values('city_name', key=lambda values: values.astype(str).str.casefold())
        default_name = (
            f"{safe_filename_component(selected_country)}_"
            f"{safe_filename_component(city_name)}_air_quality"
        )
        title = "Export city report"
    else:
        selected_country = country_combobox.get().strip()
        if not selected_country:
            messagebox.showwarning("Select a country", "Please select a country first.")
            return
        rows = data[data['country_name'] == selected_country]
        if rows.empty:
            messagebox.showinfo("No city data", "There are no city records for this country.")
            return
        rows = rows.sort_values('city_name', key=lambda values: values.astype(str).str.casefold())
        if len(rows) > 1000 and not messagebox.askyesno(
            "Large country export",
            f"This export will create {len(rows):,} charts and may take a while. Continue?",
        ):
            return
        default_name = f"{safe_filename_component(selected_country)}_air_quality"
        title = "Export country report"

    selected_path = filedialog.asksaveasfilename(
        parent=root,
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
        "One or more matching output files already exist. Replace the PDF, Markdown file, and chart folder?",
    ):
        return

    try:
        job = ReportExportJob(rows.to_dict(orient="records"), output_base)
    except Exception as error:
        messagebox.showerror("Export failed", f"Could not start the export:\n{error}")
        return

    progress_window = tk.Toplevel(root)
    progress_window.title("Creating reports")
    progress_window.transient(root)
    progress_window.resizable(False, False)
    progress_window.grab_set()
    progress_text = tk.StringVar(value=f"Preparing {job.total:,} chart(s)…")
    tk.Label(progress_window, textvariable=progress_text, padx=20, pady=12).pack(fill="x")
    progress = ttk.Progressbar(progress_window, maximum=job.total, length=360, mode="determinate")
    progress.pack(padx=20, pady=(0, 12))
    cancel_requested = {"value": False}
    cancel_button = ttk.Button(progress_window, text="Cancel")
    cancel_button.pack(pady=(0, 16))

    def request_cancel():
        cancel_requested["value"] = True
        progress_text.set("Cancelling and removing staged output…")
        cancel_button.configure(state="disabled")

    cancel_button.configure(command=request_cancel)
    progress_window.protocol("WM_DELETE_WINDOW", request_cancel)

    def export_next():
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
                root.after(1, export_next)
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
            messagebox.showerror("Export failed", f"The reports could not be created:\n{error}")

    root.after(1, export_next)

def open_feedback_dialog():
    def submit_feedback():
        feedback = feedback_text.get("1.0", tk.END).strip()
        if feedback:
            with open(project_dir / "feedback.txt", "a", encoding="utf-8") as file:
                file.write(feedback + "\n")
            messagebox.showinfo("Feedback", "Thank you for your feedback!")
            feedback_dialog.destroy()
        else:
            messagebox.showwarning("Feedback", "Please enter your feedback before submitting.")
    
    feedback_dialog = tk.Toplevel(root)
    feedback_dialog.title("Feedback")
    feedback_dialog.configure(bg='light blue')
    feedback_dialog.geometry("400x300")
    
    tk.Label(feedback_dialog, text="Please provide your feedback:", font=custom_font, bg='light blue').pack(pady=10)
    feedback_text = tk.Text(feedback_dialog, width=40, height=10, font=custom_font)
    feedback_text.pack(pady=10)
    submit_button = tk.Button(feedback_dialog, text="Submit", command=submit_feedback, font=custom_font, bg='light blue')
    submit_button.pack(pady=10)

root = tk.Tk()
root.title("Air Quality Metrics")
root.state('zoomed')  
bg_image = Image.open(project_dir / "background.png")
bg_image = bg_image.resize((root.winfo_screenwidth(), root.winfo_screenheight()), Image.LANCZOS)
bg_photo = ImageTk.PhotoImage(bg_image)

canvas = tk.Canvas(root, width=root.winfo_screenwidth(), height=root.winfo_screenheight())
canvas.pack(fill="both", expand=True)
canvas.create_image(0, 0, image=bg_photo, anchor="nw")

custom_font = tkfont.Font(family="Arial", size=14)

frame = tk.Frame(canvas, bg='light blue')
canvas.create_window(root.winfo_screenwidth()//2, root.winfo_screenheight()//2, window=frame, anchor="c")

tk.Label(frame, text="Select Country:", font=custom_font, bg='light blue').grid(row=0, column=0, padx=10, pady=10)
country_combobox = ttk.Combobox(frame, font=custom_font)
country_combobox['values'] = sorted(data['country_name'].unique())
country_combobox.grid(row=0, column=1, padx=10, pady=10)
country_combobox.bind('<<ComboboxSelected>>', update_cities)

tk.Label(frame, text="Select City:", font=custom_font, bg='light blue').grid(row=1, column=0, padx=10, pady=10)
city_combobox = ttk.Combobox(frame, font=custom_font)
city_combobox.grid(row=1, column=1, padx=10, pady=10)

plot_button = tk.Button(frame, text="Plot Data", command=plot_data_for_city, font=custom_font, bg='light blue')
plot_button.grid(row=2, column=0, columnspan=2, pady=10)

export_city_button = tk.Button(
    frame,
    text="Export City",
    command=lambda: start_report_export("city"),
    font=custom_font,
    bg='light blue',
)
export_city_button.grid(row=3, column=0, padx=10, pady=10)

export_country_button = tk.Button(
    frame,
    text="Export Country",
    command=lambda: start_report_export("country"),
    font=custom_font,
    bg='light blue',
)
export_country_button.grid(row=3, column=1, padx=10, pady=10)

feedback_button = tk.Button(frame, text="Provide Feedback", command=open_feedback_dialog, font=custom_font, bg='light blue')
feedback_button.grid(row=4, column=0, columnspan=2, pady=10)

root.mainloop()
