"""Export of a completed run.

    export.py               dispatch json / csv / html
    document.py             the printable page, sections 1 to 11
    raw_variables.py        section a
    feature_distributions.py section b
    horizons.py             sections c and d
    model_results.py        the per-model blocks inside section c
    evidence.py             section 8, the backtest rows
    run_summary.py          the short tables of sections 3, 4, 9 and 10
    price_chart.py          the forecast fan of section 9
    figures.py              SVG primitives every section draws with
    formatting.py           number, table and figure-card helpers
    normality.py            the KS / SW table shared by sections a.3 and b.3
    styles.py               every CSS rule the page ships with
"""

from __future__ import annotations

from .export import export_run

__all__ = ["export_run"]
