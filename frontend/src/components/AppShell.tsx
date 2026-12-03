import {
  Bot,
  ChevronDown,
  ClipboardCheck,
  Database,
  FileOutput,
  Home,
  LineChart,
  Menu,
  Settings2,
  ShieldCheck,
  UserCircle,
  X,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { formatDate } from "../lib/format";

interface AppShellProps {
  updatedAt: string | null;
  currentView: AppView;
  onViewChange: (view: AppView) => void;
  children: ReactNode;
  workflowStatus: ProductWorkflowStatus;
}

export type ProductWorkflowStatus = "intake" | "verified" | "training" | "awaiting" | "operational" | "error";

export type AppView = "overview" | "data" | "quality" | "config" | "training" | "forecast" | "assistant" | "logs";

const navItems = [
  { view: "overview" as const, label: "Tổng quan", icon: Home },
  { view: "data" as const, label: "Nguồn & dữ liệu", icon: Database },
  { view: "quality" as const, label: "Chất lượng dữ liệu", icon: ShieldCheck },
  { view: "config" as const, label: "Cấu hình mô hình", icon: Settings2 },
  { view: "training" as const, label: "Huấn luyện & backtest", icon: ClipboardCheck },
  { view: "forecast" as const, label: "Dự báo 5 phiên", icon: LineChart },
  { view: "assistant" as const, label: "AI Agent n8n / Đa mô hình", icon: Bot },
  { view: "logs" as const, label: "Báo cáo & xuất", icon: FileOutput },
];

const STATUS_LABELS: Record<ProductWorkflowStatus, string> = {
  intake: "Đang nhập liệu",
  verified: "Đã kiểm tra",
  training: "Đang huấn luyện",
  awaiting: "Chờ xác nhận",
  operational: "Đang vận hành",
  error: "Lỗi cần xử lý",
};

function Navigation({ currentView, onViewChange, onNavigate }: {
  currentView: AppView;
  onViewChange: (view: AppView) => void;
  onNavigate?: () => void;
}) {
  return (
    <nav className="sidebar-nav" aria-label="Điều hướng chính">
      {navItems.map(({ view, label, icon: Icon }) => (
        <button
          type="button"
          key={label}
          className={`nav-item${currentView === view ? " active" : ""}`}
          aria-current={currentView === view ? "page" : undefined}
          onClick={() => {
            onViewChange(view);
            onNavigate?.();
          }}
        >
          <Icon size={18} strokeWidth={2} aria-hidden="true" />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}

export function AppShell({ updatedAt, currentView, onViewChange, children, workflowStatus }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <button
          className="icon-button mobile-menu"
          type="button"
          aria-label="Mở menu"
          aria-expanded={drawerOpen}
          onClick={() => setDrawerOpen(true)}
        >
          <Menu size={22} aria-hidden="true" />
        </button>
        <button className="brand brand-button" type="button" onClick={() => onViewChange("overview")}>Dự báo Giá Dầu Thế Giới</button>
        <div className="topbar-meta">
          <span className="updated-at">{currentView === "overview" ? `Cập nhật: ${formatDate(updatedAt, true)}` : "Dữ liệu làm việc"}</span>
          <span className={`source-badge workflow-status ${workflowStatus}`}><i aria-hidden="true" />{STATUS_LABELS[workflowStatus]}</span>
          <button className="account-button" type="button" aria-label="Tùy chọn truy cập">
            <UserCircle size={30} strokeWidth={1.7} aria-hidden="true" />
            <span>Truy cập</span>
            <ChevronDown size={16} aria-hidden="true" />
          </button>
        </div>
      </header>

      <aside className="sidebar desktop-sidebar">
        <Navigation currentView={currentView} onViewChange={onViewChange} />
      </aside>

      {drawerOpen && (
        <div className="drawer-layer" role="presentation" onMouseDown={() => setDrawerOpen(false)}>
          <aside
            className="sidebar mobile-drawer"
            aria-label="Menu di động"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <div className="drawer-heading">
              <span>Điều hướng</span>
              <button className="icon-button" type="button" aria-label="Đóng menu" onClick={() => setDrawerOpen(false)}>
                <X size={20} aria-hidden="true" />
              </button>
            </div>
            <Navigation currentView={currentView} onViewChange={onViewChange} onNavigate={() => setDrawerOpen(false)} />
          </aside>
        </div>
      )}

      <main className="main-content">{children}</main>
    </div>
  );
}
