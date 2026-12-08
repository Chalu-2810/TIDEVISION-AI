# Local Setup

Requires Python 3.10+ (developed and tested on 3.13; Streamlit 1.66+ needs 3.11+). See `DEPLOYMENT_GUIDE.md` for configuration, Docker and troubleshooting.

**macOS / Linux**
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m src.data.pipeline --verify-only   # dataset checksum
python -m src.data.pipeline        # validate, calibrate, write data/processed + data/metadata/provenance.json
pytest                             # tests
ruff check . && mypy               # lint + types
streamlit run app.py               # dashboard at http://localhost:8501
python -m scripts.generate_docs    # regenerate docs/MODEL_EVALUATION.md and docs/DATA_QUALITY.md
python main.py                     # original freeCodeCamp certification plot -> sea_level_plot.png
```

**Windows PowerShell**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m src.data.pipeline
pytest
streamlit run app.py
```

Generating reports: open *Insights & Reports* (the Report Centre) in the app, choose a report type and options, and select *Generate report* to preview and download Markdown, PDF, a CSV bundle and a JSON manifest. For the earlier one-page PDF, in Python:
```python
from src.analysis_service import build_bundle
from src.models.forecasting import forecast
from src.reporting.report_generator import generate_pdf_report
b = build_bundle(); open("report.pdf", "wb").write(generate_pdf_report(b, forecast(b.series, "Drift (baseline)", 10, error_table=b.evaluation.errors)))
```
The dataset is the file already in the repository; there is no download step (see `DATA_SOURCES.md`, "Refreshing the data"). Optional environment variable: `TIDEVISION_DATA_DIR` (see `.env.example`).
