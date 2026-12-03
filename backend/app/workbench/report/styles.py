"""Every rule the printed report ships with, in the order the page loads them.

The report is one self-contained file: no stylesheet is fetched, so the whole
look lives here. ``DOCUMENT_CSS`` is the page shell, ``FIGURE_CSS`` belongs to
the SVG figures, ``SECTION_CSS`` to the analysis sections, and ``PRINT_CSS``
adjusts all of them for paper.
"""

from __future__ import annotations

DOCUMENT_CSS = """
:root{--ink:#10244b;--muted:#64748b;--line:#d9e2ef;--blue:#0b63e6;--blue-soft:#edf5ff;--green:#0b8f62}
*{box-sizing:border-box} body{font:14px/1.55 Arial,sans-serif;color:var(--ink);margin:0;background:#f4f7fb}
main{max-width:1080px;margin:28px auto;background:white;padding:42px;box-shadow:0 8px 30px #17325c18}
h1{font-size:30px;margin:0 0 6px} h2{font-size:20px;margin:34px 0 12px;border-bottom:2px solid var(--blue);padding-bottom:7px}
.eyebrow{color:var(--blue);font-weight:700;text-transform:uppercase;letter-spacing:.08em} .muted{color:var(--muted)}
.summary{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0} .card{border:1px solid var(--line);border-radius:10px;padding:14px;background:#fff}
.card strong{display:block;font-size:18px;margin-top:4px} table{border-collapse:collapse;width:100%;font-size:12px} th,td{border:1px solid var(--line);padding:8px;text-align:left;vertical-align:top} th{background:var(--blue-soft)}
.forecast-chart{width:100%;height:auto;border:1px solid var(--line);border-radius:10px;background:white} .grid line{stroke:#dfe7f2;stroke-width:1} .band{fill:#0b63e626} .price-line{fill:none;stroke:var(--blue);stroke-width:3} svg text{font-size:11px;fill:var(--muted)}
.notice{padding:14px;border-left:4px solid #f0a000;background:#fff8e8} code{word-break:break-all} footer{margin-top:34px;color:var(--muted);font-size:12px}
"""

FIGURE_CSS = """
.fig{width:100%;height:auto;max-width:760px;border:1px solid var(--line);border-radius:8px;background:#fff;margin:8px 0}
.fig .grid{stroke:#e3eaf4;stroke-width:1}
.fig .series{fill:none;stroke-width:2}
.fig .area{fill:rgba(91,143,249,.22);stroke:none}
.fig .bar{stroke:none}
.fig .marker{stroke-width:1.4;stroke-dasharray:5 3}
.fig .diagonal{stroke:#9aa0a6;stroke-width:1;stroke-dasharray:5 4}
.fig .tick{font-size:9px;fill:#64748b}
.fig .cell{font-size:8px;fill:#10244b}
.fig .axis-name{font-size:10px;fill:#475569;font-weight:700}
.fig .dot{stroke:#fff;stroke-width:1}
.fig-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.fig-grid figure{margin:0}
.fig-grid figcaption{font-size:11px;font-weight:700;color:#10244b}
.fig-caption{font-size:11px;color:#64748b;margin:2px 0 14px}
"""

SECTION_CSS = """
h3{font-size:16px;margin:22px 0 8px;color:#0b2f6b}
h4{font-size:14px;margin:18px 0 6px;color:#10244b}
h5{font-size:12.5px;margin:14px 0 5px;color:#334155;text-transform:uppercase;letter-spacing:.04em}
.notice-soft{padding:10px 14px;border-left:3px solid #5b8ff9;background:#f2f6fe;border-radius:0 8px 8px 0}
.matrix-pair{display:grid;grid-template-columns:minmax(200px,auto) minmax(280px,1fr);gap:14px;align-items:start}
table.matrix td,table.matrix th{text-align:center}
table.evidence{font-size:10.5px}
table.evidence td,table.evidence th{padding:4px 6px}
.hit{color:#0b8f62;font-weight:700}
.miss{color:#c0392b;font-weight:700}
small{color:#64748b;font-weight:400}
"""

PRINT_CSS = """
@media print{
  body{background:white} main{box-shadow:none;margin:0;max-width:none;padding:14mm}
  h2,h3,h4,h5{break-after:avoid} .forecast-chart,.fig,figure{break-inside:avoid}
  /* Bảng bằng chứng dài hàng trăm dòng: cho phép ngắt trang và lặp lại tiêu đề
     thay vì ép cả bảng vào một trang rồi tràn ra ngoài. */
  thead{display:table-header-group} tr{break-inside:avoid}
  .fig-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
}
"""

REPORT_CSS = DOCUMENT_CSS + FIGURE_CSS + SECTION_CSS + PRINT_CSS
