import { AlertCircle, Database, RefreshCw } from "lucide-react";

export function DashboardSkeleton() {
  return (
    <div className="dashboard-skeleton" role="status" aria-label="Đang tải dashboard">
      <div className="skeleton-block skeleton-title" />
      <div className="skeleton-kpis">
        {Array.from({ length: 4 }).map((_, index) => <div className="skeleton-block" key={index} />)}
      </div>
      <div className="skeleton-grid">
        <div className="skeleton-block" />
        <div className="skeleton-block" />
      </div>
      <span className="sr-only">Đang tải dữ liệu</span>
    </div>
  );
}

export function DashboardError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <section className="state-card error-state" role="alert">
      <AlertCircle size={30} aria-hidden="true" />
      <div>
        <h2>Không thể tải dashboard</h2>
        <p>{message}</p>
      </div>
      <button type="button" className="primary-button" onClick={onRetry}>
        <RefreshCw size={16} aria-hidden="true" /> Thử lại
      </button>
    </section>
  );
}

export function DashboardEmpty({ onRetry }: { onRetry: () => void }) {
  return (
    <section className="state-card empty-state" role="status">
      <Database size={32} aria-hidden="true" />
      <div>
        <h2>Chưa có dữ liệu dự báo</h2>
        <p>Nguồn dữ liệu chưa được nạp hoặc pipeline chưa tạo forecast cho bộ lọc hiện tại.</p>
      </div>
      <button type="button" className="secondary-button" onClick={onRetry}>
        <RefreshCw size={16} aria-hidden="true" /> Kiểm tra lại
      </button>
    </section>
  );
}
