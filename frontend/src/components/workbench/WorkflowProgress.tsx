import { Check } from "lucide-react";

export interface WorkflowProgressState {
  hasData: boolean;
  mappingReady: boolean;
  qualityPassed: boolean;
  runReady: boolean;
  active: boolean;
}

const LABELS = ["Chọn dữ liệu", "Ánh xạ cột", "Kiểm tra", "Xác nhận / publish"];

export function WorkflowProgress({ state }: { state: WorkflowProgressState }) {
  const complete = [state.hasData, state.mappingReady, state.qualityPassed, state.active];
  const activeIndex = state.active
    ? 3
    : state.runReady
      ? 3
      : !state.hasData
        ? 0
        : !state.mappingReady
          ? 1
          : !state.qualityPassed
            ? 2
            : 3;

  return (
    <ol className="workflow-steps" aria-label="Tiến trình đưa mô hình vào vận hành">
      {LABELS.map((label, index) => (
        <li
          className={`${complete[index] ? "complete" : ""}${activeIndex === index && !state.active ? " active" : ""}`.trim()}
          key={label}
          aria-current={activeIndex === index && !state.active ? "step" : undefined}
        >
          <span>{complete[index] ? <Check size={16} strokeWidth={2.5} aria-hidden="true" /> : index + 1}</span>
          <strong>{label}</strong>
        </li>
      ))}
    </ol>
  );
}

