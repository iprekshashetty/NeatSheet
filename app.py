import io
import pandas as pd
from flask import Flask, render_template, request, send_file

from cleaner import process_dataframe

app = Flask(__name__)

# In-memory store for the latest cleaned CSV download
last_cleaned_csv: bytes = b""


@app.route("/", methods=["GET", "POST"])
def index():
    global last_cleaned_csv
    report = None
    preview_html = None
    error = None

    if request.method == "POST":
        file = request.files.get("file")
        use_ai = request.form.get("use_ai") == "on"

        if not file or file.filename == "":
            error = "Please upload a CSV or Excel (.xlsx) file."
        else:
            try:
                if file.filename.lower().endswith(".xlsx"):
                    df = pd.read_excel(file, dtype=str)
                elif file.filename.lower().endswith(".csv"):
                    df = pd.read_csv(file, dtype=str)
                else:
                    error = "Unsupported file type. Please upload .csv or .xlsx."
                    return render_template("index.html", error=error)

                cleaned_df, report = process_dataframe(df, use_ai=use_ai)
                last_cleaned_csv = cleaned_df.to_csv(index=False).encode("utf-8")
                preview_html = cleaned_df.head(50).to_html(
                    classes="table table-striped table-sm",
                    index=False,
                    border=0,
                )
            except Exception as exc:
                error = f"Could not process file: {exc}"

    return render_template(
        "index.html",
        report=report,
        preview_html=preview_html,
        error=error,
    )


@app.route("/download")
def download():
    if not last_cleaned_csv:
        return "No cleaned file available yet.", 404
    return send_file(
        io.BytesIO(last_cleaned_csv),
        mimetype="text/csv",
        as_attachment=True,
        download_name="cleaned_registrations.csv",
    )


if __name__ == "__main__":
    app.run(debug=True)