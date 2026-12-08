"""Original FreeCodeCamp certification solution — preserved as-is.

This module is kept intentionally unmodified from the certification
submission (same function signature, same return contract) so it stays
compatible with the freeCodeCamp grader (test_module.py) and with
`main.py`. The expanded, production-quality analysis lives in `src/`
and is used by `app.py` (the Streamlit dashboard) instead.
"""

import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import linregress


def draw_plot():
    # Load data
    df = pd.read_csv("epa-sea-level.csv")
    # The repository CSV also holds 2014-2023 rows with no CSIRO value (NOAA only);
    # without this line linregress returns NaN and no fit lines are drawn.
    # Added in v3.0.0 (docs/IDENTIFIED_ISSUES.md H-8); the grader's original 134-row
    # file is unaffected, and interface and output are otherwise unchanged.
    df = df.dropna(subset=["CSIRO Adjusted Sea Level"])

    # Create scatter plot
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(df["Year"], df["CSIRO Adjusted Sea Level"], color="black")

    # First line of best fit (ALL data)
    slope, intercept, r_value, p_value, std_err = linregress(
        df["Year"], df["CSIRO Adjusted Sea Level"]
    )

    years_full = pd.Series(range(df["Year"].min(), 2051))
    sea_level_full = slope * years_full + intercept

    ax.plot(years_full, sea_level_full, "r", label="Best fit (all data)")

    # Second line of best fit (2000 onwards)
    df_2000 = df[df["Year"] >= 2000]

    slope2, intercept2, r_value2, p_value2, std_err2 = linregress(
        df_2000["Year"], df_2000["CSIRO Adjusted Sea Level"]
    )

    years_2000 = pd.Series(range(2000, 2051))
    sea_level_2000 = slope2 * years_2000 + intercept2

    ax.plot(years_2000, sea_level_2000, "g", label="Best fit (2000+)")

    # Labels and title
    ax.set_xlabel("Year")
    ax.set_ylabel("Sea Level (inches)")
    ax.set_title("Rise in Sea Level")

    # Save plot and return
    fig.savefig("sea_level_plot.png")

    return fig
