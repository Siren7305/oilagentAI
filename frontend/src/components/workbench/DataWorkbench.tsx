import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  FileSpreadsheet,
  FileUp,
  Info,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { previewWorkbenchFile } from "../../lib/api";
import type { WorkbenchField, WorkbenchPreview } from "../../types/api";
import { WorkflowProgress, type WorkflowProgressState } from "./WorkflowProgress";
import { TableFrame } from "../TableFrame";

// Record<WorkbenchField, ...> makes this exhaustive: adding a canonical field
// to the type without listing it here is a compile error, so the dropdown can
// never drift behind the backend again.
const FIELD_LABELS: Record<WorkbenchField, string> = {
  date: "Ngày giao dịch",
  brent_close: "Giá Brent",
  wti_close: "Giá WTI",
  dxy_close: "DXY",
  gold_close: "Giá vàng",
  vix_close: "VIX",
  ovx_close: "OVX (biến động dầu)",
  sp500_close: "S&P 500",
  us10y_yield: "Lợi suất Mỹ 10 năm",
  brent_high: "Brent High (tùy chọn)",
  brent_low: "Brent Low (tùy chọn)",
  wti_high: "WTI High (tùy chọn)",
  wti_low: "WTI Low (tùy chọn)",
};

const FIELD_OPTIONS: { value: WorkbenchField | ""; label: string }[] = [
  { value: "", label: "Không sử dụng" },
  ...(Object.entries(FIELD_LABELS) as [WorkbenchField, string][]).map(([value, label]) => ({ value, label })),
];

const SOURCES = [
  { label: "Brent & WTI", source: "U.S. EIA", href: "https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm" },
  { label: "DXY / USD", source: "FRED", href: "https://fred.stlouisfed.org/categories/94" },
  { label: "Gold", source: "FRED", href: "https://fred.stlouisfed.org/categories/32217" },
  { label: "VIX", source: "Cboe", href: "https://www.cboe.com/tradable_products/vix/vix_historical_data/" },
  { label: "S&P 500", source: "FRED", href: "https://fred.stlouisfed.org/series/SP500" },
  { label: "US10Y", source: "U.S. Treasury", href: "https://home.treasury.gov/resource-center/data-chart-center/interest-rates" },
];

type SourceTab = "file" | "paste" | "sources";

interface DataWorkbenchProps {
  preview: WorkbenchPreview | null;
  mapping: Record<string, WorkbenchField | "">;
  onPreview: (preview: WorkbenchPreview, mapping: Record<string, WorkbenchField | "">) => void;
  onMappingChange: (mapping: Record<string, WorkbenchField | "">) => void;
  onContinue: () => void;
  workflowState: WorkflowProgressState;
}

function formatCount(value: number) {
  return new Intl.NumberFormat("vi-VN").format(value);
}

export function DataWorkbench({ preview, mapping, onPreview, onMappingChange, onContinue, workflowState }: DataWorkbenchProps) {
  const [tab, setTab] = useState<SourceTab>("file");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pasteValue, setPasteValue] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const loadFile = async (file: File) => {
    setBusy(true);
    setError(null);
    try {
      const next = await previewWorkbenchFile(file);
      onPreview(next, next.suggestedMapping);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể đọc tệp dữ liệu.");
    } finally {
      setBusy(false);
    }
  };

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    const file = event.dataTransfer.files[0];
    if (file) void loadFile(file);
  };

  const importPaste = () => {
    const content = pasteValue.trim();
    if (!content) {
      setError("Hãy dán dữ liệu CSV trước khi kiểm tra.");
      return;
    }
    void loadFile(new File([content], "du-lieu-dan.csv", { type: "text/csv" }));
  };

  const minimumReady = workflowState.mappingReady;
  const quality = preview?.quality;

  return (
    <div className="workbench-page">
      <header className="workbench-heading">
        <div>
          <h1>Nguồn & dữ liệu</h1>
          <p>Tải dữ liệu của bạn, ánh xạ về schema chuẩn và kiểm tra trước khi huấn luyện.</p>
        </div>
      </header>

      <WorkflowProgress state={workflowState} />

      <div className="data-workspace-grid">
        <section className="workbench-panel data-import-panel">
          <div className="workbench-tabs" role="tablist" aria-label="Cách nhập dữ liệu">
            <button className={tab === "file" ? "selected" : ""} role="tab" aria-selected={tab === "file"} onClick={() => setTab("file")}><FileSpreadsheet size={16} />Tải tệp</button>
            <button className={tab === "paste" ? "selected" : ""} role="tab" aria-selected={tab === "paste"} onClick={() => setTab("paste")}><Database size={16} />Dán dữ liệu</button>
            <button className={tab === "sources" ? "selected" : ""} role="tab" aria-selected={tab === "sources"} onClick={() => setTab("sources")}><ExternalLink size={16} />Tìm nguồn</button>
          </div>

          {tab === "file" && (
            <div className={`upload-zone${preview ? " loaded" : ""}`} onDragOver={(event) => event.preventDefault()} onDrop={onDrop}>
              <div className="upload-icon"><FileUp size={31} strokeWidth={1.8} /></div>
              <div className="upload-copy">
                <button type="button" onClick={() => inputRef.current?.click()}>{preview ? "Chọn tệp khác" : "Chọn CSV hoặc XLSX"}</button>
                <span>Kéo và thả tệp vào đây hoặc chọn để duyệt</span>
                <input ref={inputRef} className="sr-only" aria-label="Chọn tệp dữ liệu" type="file" accept=".csv,.xlsx,.xls" onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void loadFile(file);
                }} />
              </div>
              {busy ? (
                <div className="loaded-file"><LoaderCircle className="spin" size={26} /><div><strong>Đang đọc dữ liệu</strong><span>Kiểm tra cấu trúc tệp...</span></div></div>
              ) : preview ? (
                <div className="loaded-file"><FileSpreadsheet size={30} /><div><strong>{preview.filename}</strong><span>{formatCount(preview.rowCount)} dòng · {preview.columns.length} cột</span></div><CheckCircle2 className="valid-icon" size={19} /></div>
              ) : null}
            </div>
          )}

          {tab === "paste" && (
            <div className="paste-area">
              <label htmlFor="paste-data">Dán CSV có hàng tiêu đề</label>
              <textarea id="paste-data" value={pasteValue} onChange={(event) => setPasteValue(event.target.value)} placeholder={"date,brent_close,wti_close,...\n2026-05-01,63.12,59.87,..."} />
              <button className="secondary-button" type="button" onClick={importPaste}><ShieldCheck size={16} />Đọc dữ liệu đã dán</button>
            </div>
          )}

          {tab === "sources" && (
            <div className="source-catalog">
              <div className="source-guidance"><Info size={18} /><p>Khách tự chọn và tải dữ liệu từ nguồn có quyền sử dụng. Ứng dụng không tự scrape website hoặc gửi API key từ trình duyệt.</p></div>
              <div className="source-list">
                {SOURCES.map((item) => (
                  <a key={item.label} href={item.href} target="_blank" rel="noreferrer"><span><strong>{item.label}</strong><small>{item.source}</small></span><ExternalLink size={16} /></a>
                ))}
              </div>
            </div>
          )}

          {error && <div className="workbench-error" role="alert"><AlertTriangle size={17} />{error}</div>}

          {preview && (
            <TableFrame className="mapping-table-wrap" label={`Ánh xạ cột dữ liệu · ${preview.filename}`}>
              <table className="mapping-table">
                <thead><tr><th>Cột của bạn</th><th>Trường chuẩn</th><th>Trạng thái</th></tr></thead>
                <tbody>
                  {preview.columns.map((column) => {
                    const value = mapping[column] ?? "";
                    return (
                      <tr key={column}>
                        <td>{column}</td>
                        <td>
                          <label><span className="sr-only">Trường chuẩn cho {column}</span>
                            <select value={value} onChange={(event) => onMappingChange({ ...mapping, [column]: event.target.value as WorkbenchField | "" })}>
                              {FIELD_OPTIONS.map((option) => <option key={option.value || "skip"} value={option.value}>{option.label}</option>)}
                            </select>
                          </label>
                        </td>
                        <td className={value ? "mapping-valid" : "mapping-skip"}>{value ? <><CheckCircle2 size={16} />Hợp lệ</> : "Không dùng"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </TableFrame>
          )}
        </section>

        <aside className="workbench-panel import-summary">
          <h2>Tóm tắt nhập liệu</h2>
          <dl>
            <div><dt>Thời gian</dt><dd>{preview?.dateRange.from && preview?.dateRange.to ? `${preview.dateRange.from} – ${preview.dateRange.to}` : "Chưa xác định"}</dd></div>
            <div><dt>Số phiên</dt><dd>{formatCount(preview?.rowCount ?? 0)}</dd></div>
            <div><dt>Thiếu dữ liệu</dt><dd>{quality ? `${formatCount(quality.missingCells)} ô` : "—"}</dd></div>
            <div><dt>Trùng ngày</dt><dd>{quality ? formatCount(quality.duplicateDates) : "—"}</dd></div>
          </dl>
          <div className="preserve-note"><Info size={19} /><p>Dữ liệu gốc được giữ nguyên. Mọi chỉnh sửa chỉ áp dụng trên bản làm việc.</p></div>
          {quality?.warnings.length ? <div className="quality-warnings"><strong>Cần chú ý</strong>{quality.warnings.map((warning) => <p key={warning}>{warning}</p>)}</div> : null}
        </aside>
      </div>

      <footer className="workbench-commandbar">
        <div>
          <a className="secondary-button" href="/oil-agent-data-template.xlsx" download><Download size={17} />Tải file mẫu</a>
        </div>
        <button className="primary-button command-primary" type="button" disabled={!preview || !minimumReady} onClick={onContinue}><ShieldCheck size={17} />Kiểm tra dữ liệu</button>
      </footer>
    </div>
  );
}
