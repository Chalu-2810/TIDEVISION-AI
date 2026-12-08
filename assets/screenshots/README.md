# Screenshots - capture guide

This folder intentionally contains **no screenshots**. They must be captured from a locally running instance;
the environment this project was built in cannot launch a browser against Streamlit, and a fabricated or mocked-up
image would be worse than an honest gap. The main README therefore embeds no images.

## Capture

```bash
pip install -r requirements.txt
streamlit run app.py
```

At a normal desktop browser width (about 1440 px), capture one image per page of the v3 dashboard:

| Filename | Page | What to show |
|---|---|---|
| `01_overview.png` | Global Intelligence Overview | KPI row, calibration banner, key insights |
| `02_explorer.png` | Historical Sea Level Explorer | history chart with source markers |
| `03_pipeline.png` | OceanData Pipeline & Lineage | dataset inventory, checksum status, overlap-inference table |
| `05_analytics.png` | Analytics & Statistical Intelligence | trend table and regression tests |
| `06_forecast.png` | TideCast Forecasting Engine | forecast with empirical interval, horizon changed from the default |
| `07_models.png` | Model Intelligence & Diagnostics | validation versus test metrics, residual diagnostics |
| `08_uncertainty.png` | Uncertainty & Sensitivity Lab | calibration-window sensitivity |
| `09_reports.png` | Insights & Reports | download buttons |

Keep files as PNG, under about 500 KB each.

## After capturing

Add the images here, then add `![...](assets/screenshots/<file>.png)` lines to the README's *Dashboard launch* section.
`tests/test_release_consistency.py` fails if the README embeds an image file that does not exist, so a broken link cannot be committed.
Only capture what the running app actually shows; do not edit the images.
