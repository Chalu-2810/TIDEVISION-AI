"""The original freeCodeCamp contract must keep working (mirrors the grader's checks)."""

import shutil

import matplotlib

matplotlib.use("Agg")

from src import config as C  # noqa: E402


def test_draw_plot_contract(tmp_path, monkeypatch):
    shutil.copy(C.RAW_DATA_PATH, tmp_path / "epa-sea-level.csv")
    monkeypatch.chdir(tmp_path)
    from sea_level_predictor import draw_plot

    fig = draw_plot()
    ax = fig.axes[0]
    assert ax.get_xlabel() == "Year" and ax.get_ylabel() == "Sea Level (inches)" and ax.get_title() == "Rise in Sea Level"
    assert len(ax.collections[0].get_offsets()) == 134  # CSIRO observations
    lines = ax.get_lines()
    assert len(lines) == 2 and lines[0].get_xdata()[-1] == 2050 and lines[1].get_xdata()[0] == 2000
    # values computed independently with scipy.stats.linregress on the 134 CSIRO rows (slopes 0.06288 and 0.16112 in/yr)
    assert abs(lines[0].get_ydata()[-1] - 10.1541) < 1e-3 and abs(lines[1].get_ydata()[-1] - 15.1104) < 1e-3
    assert (tmp_path / "sea_level_plot.png").exists()
