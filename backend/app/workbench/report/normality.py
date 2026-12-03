"""The Kolmogorov–Smirnov / Shapiro–Wilk table, shared by sections a.3 and b.3.

Both sections read the same ``normality`` block; only the key that names the
variable differs (``symbol`` for raw prices, ``name`` for features).
"""

from __future__ import annotations

from html import escape

from .formatting import number_text, p_value_text

HEADERS = [
    "Biến",
    "KS statistic",
    "KS df",
    "KS P_value",
    "SW statistic",
    "SW df",
    "SW P_value",
    "Kết luận ở mức 5%",
]


def rows(variables: list[dict], name_key: str) -> list[list[str]]:
    table_rows = []
    for item in variables:
        normality = item.get("normality") or {}
        ks = normality.get("kolmogorov_smirnov") or {}
        sw = normality.get("shapiro_wilk") or {}
        # Shapiro–Wilk is the stronger test, so it decides when both ran.
        decisive = sw.get("p_value") if sw.get("p_value") is not None else ks.get("p_value")
        verdict = "—" if decisive is None else ("Bác bỏ H0 — không chuẩn" if float(decisive) < 0.05 else "Chưa bác bỏ H0")
        table_rows.append(
            [
                f"<code>{escape(str(item.get(name_key)))}</code>",
                number_text(ks.get("statistic")),
                str(ks.get("df") or 0),
                p_value_text(ks.get("p_value")),
                number_text(sw.get("statistic")),
                str(sw.get("df") or 0),
                p_value_text(sw.get("p_value")),
                verdict,
            ]
        )
    return table_rows
