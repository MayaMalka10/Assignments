import os
import re
import io
import json
import base64
import threading
import webbrowser
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from flask import Flask, render_template, request, send_file

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXAMPLE_FILE_PATH = os.path.join(BASE_DIR, "EXP.30 Results.xlsx")


def _extract_concentration(sample_name: str) -> str:
    """Extracts a concentration label (e.g. '10nM', '25nM') if present in the sample name."""
    match = re.search(r"(\d+(?:\.\d+)?\s*[nuµm]?M)", sample_name, re.IGNORECASE)
    if match:
        return match.group(1).replace(" ", "").lower()
    return "default"


def calculate_qpcr_from_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates dCt, ddCt, and Fold Change (2^-ddCt) from a raw qPCR DataFrame.
    Expects columns: 'Sample Name', 'Target Name', and 'Ct Mean'.
    """
    required_cols = {"Sample Name", "Target Name", "Ct Mean"}
    if not required_cols.issubset(df.columns):
        missing = required_cols - set(df.columns)
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")

    clean_df = df[["Sample Name", "Target Name", "Ct Mean"]].copy()
    clean_df["Sample Name"] = clean_df["Sample Name"].astype(str).str.strip()
    clean_df["Target Name"] = clean_df["Target Name"].astype(str).str.strip()
    clean_df["Ct Mean"] = pd.to_numeric(clean_df["Ct Mean"], errors="coerce")
    clean_df = clean_df.dropna(subset=["Ct Mean"])

    pivoted = clean_df.pivot_table(
        index="Sample Name", columns="Target Name", values="Ct Mean", aggfunc="mean"
    )

    if "RRBP1" not in pivoted.columns or "GAPDH" not in pivoted.columns:
        raise ValueError(
            "Missing required target gene ('RRBP1') or reference gene ('GAPDH') in the dataset."
        )

    pivoted = pivoted.dropna(subset=["RRBP1", "GAPDH"])
    if pivoted.empty:
        raise ValueError("No valid paired Ct values found for RRBP1 and GAPDH.")

    pivoted["dCt"] = pivoted["RRBP1"] - pivoted["GAPDH"]

    control_rows = pivoted[pivoted.index.str.contains("siNT", case=False, na=False)]
    if control_rows.empty:
        raise ValueError("No control sample ('siNT') found in the dataset.")

    control_map = {}
    for sample_name, row in control_rows.iterrows():
        conc_key = _extract_concentration(sample_name)
        control_map[conc_key] = row["dCt"]
    default_control_dct = float(control_rows["dCt"].mean())

    results = []
    for sample_name, row in pivoted.iterrows():
        conc_key = _extract_concentration(sample_name)
        ctrl_dct = control_map.get(conc_key, default_control_dct)
        ddct = row["dCt"] - ctrl_dct
        fold_change = 2 ** (-ddct)

        results.append(
            {
                "Sample Name": sample_name,
                "RRBP1 Ct": round(float(row["RRBP1"]), 3),
                "GAPDH Ct": round(float(row["GAPDH"]), 3),
                "dCt": round(float(row["dCt"]), 3),
                "Control dCt": round(float(ctrl_dct), 3),
                "ddCt": round(float(ddct), 3),
                "Fold Change": round(float(fold_change), 3),
            }
        )

    return pd.DataFrame(results)


def generate_fold_change_chart(results_df: pd.DataFrame) -> str:
    """Generates a base64-encoded PNG bar chart of Fold Change per sample."""
    fig, ax = plt.subplots(figsize=(8, 4.5))

    samples = results_df["Sample Name"].tolist()
    values = results_df["Fold Change"].tolist()

    colors = []
    for sample, val in zip(samples, values):
        if "sint" in sample.lower() or abs(val - 1.0) < 1e-6:
            colors.append("#64748b")  # Control baseline (gray)
        elif val < 1.0:
            colors.append("#2563eb")  # Downregulation (blue)
        else:
            colors.append("#dc2626")  # Upregulation (red)

    bars = ax.bar(samples, values, color=colors, width=0.55, edgecolor="#1e293b", linewidth=0.6)
    ax.axhline(1.0, color="#0f172a", linestyle="--", linewidth=1.2, label="Control Baseline (1.0)")

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.03,
            f"{val:.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )

    ax.set_ylabel("Fold Change (2^-ddCt)", fontsize=11)
    ax.set_title("Relative Gene Expression (Fold Change per Sample)", fontsize=13, fontweight="bold")
    ax.set_ylim(0, max(values + [1.2]) * 1.2)
    plt.xticks(rotation=25, ha="right")
    ax.legend(loc="upper right")
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


@app.route("/", methods=["GET", "POST"])
def index():
    results = None
    results_json = None
    chart_img = None
    error = None
    source_label = None

    if request.method == "POST":
        try:
            if "use_example" in request.form:
                if not os.path.exists(EXAMPLE_FILE_PATH):
                    raise FileNotFoundError(f"Example file not found at: {EXAMPLE_FILE_PATH}")
                df = pd.read_excel(EXAMPLE_FILE_PATH)
                source_label = "EXP.30 Results.xlsx (Built-in Example)"
            elif "file" in request.files and request.files["file"].filename != "":
                uploaded_file = request.files["file"]
                df = pd.read_excel(uploaded_file)
                source_label = uploaded_file.filename
            else:
                raise ValueError("Please select an Excel (.xlsx) file to upload or click 'Load Example Data'.")

            results_df = calculate_qpcr_from_df(df)
            results = results_df.to_dict(orient="records")
            results_json = json.dumps(results)
            chart_img = generate_fold_change_chart(results_df)

        except Exception as e:
            error = str(e)

    return render_template(
        "index.html",
        results=results,
        results_json=results_json,
        chart_img=chart_img,
        error=error,
        source_label=source_label,
    )


@app.route("/download", methods=["POST"])
def download():
    results_json = request.form.get("results_json")
    if not results_json:
        return "No results available to download.", 400

    records = json.loads(results_json)
    df = pd.DataFrame(records)

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="qPCR Results")
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="qPCR_Fold_Change_Results.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")


if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        threading.Timer(1.0, open_browser).start()
    app.run(debug=True)