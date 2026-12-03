"""Number, table and figure primitives shared by every section of the report.

The report is a standalone HTML file, so each section builds its own markup
from the saved run payload. These helpers keep the reading conventions — em
dash for a missing number, comma-free English decimals, Vietnamese p-value
convention — identical across sections.
"""

from __future__ import annotations

from html import escape


def number_text(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{float(value):.{digits}f}"


def percent_text(value: float | None, digits: int = 1) -> str:
    return "—" if value is None else f"{float(value):.{digits}%}"


def p_value_text(value: float | None) -> str:
    """Quy ước báo cáo: dưới 0,001 ghi là chặn trên chứ không ghi 0."""

    if value is None:
        return "—"
    return "&lt; 0,001" if float(value) < 0.001 else f"{float(value):.3f}"


def html_table(headers: list[str], rows: list[list[str]], *, css_class: str = "") -> str:
    if not rows:
        return ""
    head = "".join(f"<th>{header}</th>" for header in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    attribute = f' class="{css_class}"' if css_class else ""
    return f"<table{attribute}><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def figure_card(title: str, figure: str, note: str = "") -> str:
    if not figure:
        return ""
    caption = f"<figcaption>{escape(title)}</figcaption>"
    detail = f'<p class="fig-caption">{escape(note)}</p>' if note else ""
    return f"<figure>{caption}{figure}{detail}</figure>"
