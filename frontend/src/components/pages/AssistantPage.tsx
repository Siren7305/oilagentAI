import { GeminiAssistant } from "../assistant/GeminiAssistant";
import { WorkflowProgress, type WorkflowProgressState } from "../workbench/WorkflowProgress";
import type { DashboardData, DashboardFilters, WorkbenchRun } from "../../types/api";

interface AssistantPageProps {
  filters: DashboardFilters;
  data: DashboardData | null;
  run: WorkbenchRun | null;
  onRunApplied: (run: WorkbenchRun) => void;
  workflowState: WorkflowProgressState;
}

export function AssistantPage({ filters, data, run, onRunApplied, workflowState }: AssistantPageProps) {
  return (
    <div className="summary-page agent-workspace-page">
      <header className="workbench-heading">
        <div>
          <h1>AI Agent n8n / Đa mô hình</h1>
          <p>
            Chọn Gemini, OpenAI hoặc Groq để đọc dữ liệu biểu đồ, biến đã ánh xạ, đặc trưng và kết quả
            ba mô hình; mọi hành động đều cần xác nhận.
          </p>
        </div>
      </header>
      <WorkflowProgress state={workflowState} />
      <GeminiAssistant
        filters={filters}
        data={data}
        workbenchRun={run}
        onRunApplied={onRunApplied}
        variant="workspace"
      />
    </div>
  );
}
