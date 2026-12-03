import { useRef, useState } from "react";
import { AppShell, type AppView } from "./components/AppShell";
import { AssistantPage } from "./components/pages/AssistantPage";
import { OverviewPage } from "./components/pages/OverviewPage";
import { DataWorkbench } from "./components/workbench/DataWorkbench";
import { ModelWorkbench } from "./components/workbench/ModelWorkbench";
import { WorkbenchSummary } from "./components/workbench/WorkbenchSummary";
import { useDashboard } from "./hooks/useDashboard";
import { useWorkbenchSession } from "./hooks/useWorkbenchSession";
import { DEFAULT_FILTERS, REPLAY_RANGE, createLiveRange } from "./lib/dateRanges";
import { deriveWorkflowState, deriveWorkflowStatus } from "./lib/workflowState";
import type { Benchmark, DashboardFilters, DashboardMode } from "./types/api";

const SUMMARY_VIEWS = ["quality", "training", "forecast", "logs"] as const;

type SummaryView = (typeof SUMMARY_VIEWS)[number];

function isSummaryView(view: AppView): view is SummaryView {
  return (SUMMARY_VIEWS as readonly AppView[]).includes(view);
}

export default function App() {
  const [currentView, setCurrentView] = useState<AppView>("overview");
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  // Each mode keeps the window the user last looked at, so switching back and
  // forth does not reset the chart range.
  const rangesByMode = useRef<Record<DashboardMode, Pick<DashboardFilters, "from" | "to">>>({
    replay: REPLAY_RANGE,
    live: createLiveRange(),
  });
  const { data, loading, error, refresh } = useDashboard(filters);
  const session = useWorkbenchSession({
    benchmark: filters.benchmark,
    onTargetChange: (target: Benchmark) => setFilters((current) => ({ ...current, benchmark: target })),
    onNavigate: setCurrentView,
  });

  const workflowState = deriveWorkflowState({
    preview: session.preview,
    mapping: session.mapping,
    qualityReviewed: session.qualityReviewed,
    run: session.run,
    activeRunId: session.activeRunId,
  });
  const workflowStatus = deriveWorkflowStatus(workflowState, {
    training: session.training,
    failed: Boolean(session.trainingError || session.activationError),
  });

  const updateFilters = (next: DashboardFilters) => {
    rangesByMode.current[filters.mode] = { from: filters.from, to: filters.to };
    if (next.mode !== filters.mode) {
      setFilters({ ...next, ...rangesByMode.current[next.mode] });
      return;
    }
    rangesByMode.current[next.mode] = { from: next.from, to: next.to };
    setFilters(next);
  };

  const changeView = (view: AppView) => {
    if (view === "quality" && session.preview) session.markQualityReviewed();
    setCurrentView(view);
  };

  return (
    <AppShell
      updatedAt={data?.meta.updatedAt ?? null}
      currentView={currentView}
      onViewChange={changeView}
      workflowStatus={workflowStatus}
    >
      {currentView === "data" ? (
        <DataWorkbench
          preview={session.preview}
          mapping={session.mapping}
          onPreview={session.applyPreview}
          onMappingChange={session.changeMapping}
          onContinue={() => {
            session.markQualityReviewed();
            setCurrentView("quality");
          }}
          workflowState={workflowState}
        />
      ) : currentView === "config" ? (
        <ModelWorkbench
          preview={session.preview}
          mapping={session.mapping}
          config={session.config}
          run={session.run}
          busy={session.training}
          error={session.trainingError}
          onChange={session.setConfig}
          onTrain={(configOverride) => void session.startTraining(configOverride)}
          onGoData={() => setCurrentView("data")}
          onReset={session.reset}
          workflowState={workflowState}
        />
      ) : currentView === "assistant" ? (
        <AssistantPage
          filters={filters}
          data={data}
          run={session.run}
          onRunApplied={session.hydrateAppliedRun}
          workflowState={workflowState}
        />
      ) : isSummaryView(currentView) ? (
        <WorkbenchSummary
          view={currentView}
          preview={session.preview}
          run={session.run}
          onGoData={() => setCurrentView("data")}
          onGoConfig={() => setCurrentView("config")}
          workflowState={workflowState}
          activationBusy={session.activationBusy}
          activationError={session.activationError}
          onActivate={(runId) => void session.activate(runId)}
        />
      ) : (
        <OverviewPage
          filters={filters}
          onFiltersChange={updateFilters}
          data={data}
          loading={loading}
          error={error}
          reload={refresh}
          run={session.run}
          onRunApplied={session.hydrateAppliedRun}
          onConfigure={() => setCurrentView(session.run ? "training" : "data")}
          modelChoice={session.chartModelChoice}
          onModelChoiceChange={session.setChartModelChoice}
          compareAll={session.compareAllModels}
          onCompareAllChange={session.setCompareAllModels}
        />
      )}
    </AppShell>
  );
}
