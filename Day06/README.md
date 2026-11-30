# Day 06 Assignment - Enhanced qPCR Fold Change Web Application

In this assignment, I extended my interactive qPCR Fold Change (`2^-ddCt`) Flask application with visual data plotting, Excel export functionality, automatic browser launching, and dependency management.

## Required vs. Optional Files
To make it clear which files are needed to run the web app versus run tests:
* **Core Web App Files (Required to run the app):**
  * `app.py` – Main Flask server, qPCR calculation logic, bar chart generator, and Excel export route.
  * `templates/index.html` – HTML/CSS user interface.
  * `EXP.30 Results.xlsx` – Built-in experimental dataset used by the **Load Example Data** button.
  * `requirements.txt` – List of third-party Python packages.
* **Testing & Documentation Files (Not needed to run the app):**
  * `test_app.py` – Automated `pytest` unit tests.
  * `README.md` – Setup instructions and AI prompt log.

## How to Run

1. Open a terminal inside the `Day06` folder and install the required dependencies:
```bash
pip install -r requirements.txt
```

2. Launch the web application:
```bash
python app.py
```
Your default web browser will automatically open at `http://127.0.0.1:5000`. From there, you can upload an `.xlsx` file or click **Load Example Data (EXP.30)** to view the results table, inspect the Fold Change bar chart, and download the results as an Excel file.

3. Run the automated unit tests:
```bash
python -m pytest
```

## New Features Added in Day 06
1. **Fold Change Bar Chart (`generate_fold_change_chart`):** Generates a `matplotlib` bar chart below the results table with a dashed reference line at `1.0` and color-coded bars for control, downregulation (`< 1.0`), and upregulation (`> 1.0`).
2. **Excel Results Export (`/download`):** Added a **Download Results (.xlsx)** button that exports the calculated `dCt`, `ddCt`, and `Fold Change` table directly to an Excel spreadsheet in memory.
3. **Automatic Browser Opening:** Uses Python's `webbrowser` and `threading.Timer` to open `http://127.0.0.1:5000` automatically when starting the server.
4. **Expanded Unit Tests & `requirements.txt`:** Added tests verifying PNG chart generation and the `/download` Excel endpoint, along with a `requirements.txt` file.

## Prompts Used with AI
* **Feature Extension Prompt:** "Extend my Flask qPCR Fold Change app for Day 06 by adding: (1) a matplotlib bar chart of 2^-ddCt Fold Change per sample below the results table with a baseline at 1.0, (2) a button to download the calculated results table as an .xlsx file without creating temp files on disk, and (3) automatic browser opening when running app.py."
* **Testing & Packaging Prompt:** "Update test_app.py to also test the base64 PNG chart generation and the /download Excel route using Flask's test client, and generate a requirements.txt file."