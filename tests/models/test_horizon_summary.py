"""The per-horizon summary must separate RMSE rankings from statistical evidence."""

import numpy as np
import pandas as pd

from src.evaluation import comparison as K


def test_dm_reports_reason_when_not_computable():
    r = K.diebold_mariano(np.array([1.0, 2, 3]), np.array([1.5, 2.5, 3.5]), horizon=1)
    assert np.isnan(r["p_value"]) and r["reason"]


def test_horizon_summary_on_real_evaluation():
    from src.analysis_service import build_bundle

    ev = build_bundle().evaluation
    hs = K.horizon_summary(ev.errors, ev.metrics, ev.baselines)
    assert set(hs["Phase"]) == {"validation", "test"} and set(hs["Horizon"]) == {1, 5, 10, 20}
    assert (hs["Forecast cases"] > 0).all()
    h20 = hs[(hs["Horizon"] == 20) & (hs["Phase"] == "test")].iloc[0]
    # lower RMSE but untestable -> must not be described as a win
    assert np.isnan(h20["DM p-value"]) and "not possible" in h20["Interpretation"]
    assert isinstance(hs, pd.DataFrame)
