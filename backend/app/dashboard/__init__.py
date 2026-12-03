"""The dashboard read model, assembled from four independent queries.

    queries.py        every read the payload needs
    series.py         one chart row per trading date
    metrics.py        metric rows and the best model of each window
    forecast_path.py  the five-session path, its summary and its timeline
    view.py           puts them together into the payload the UI renders
"""

from __future__ import annotations

from .view import build_dashboard, run_detail

__all__ = ["build_dashboard", "run_detail"]
