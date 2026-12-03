import type { WorkbenchRun } from "../../types/api";

/**
 * How the three models differ, as short labelled lines.
 *
 * Runs saved before the points existed only carry the joined paragraph, so
 * that is rendered instead rather than leaving the panel empty.
 */
export function ComparisonNotes({ run }: { run: WorkbenchRun }) {
  if (run.comparisonPoints.length === 0) {
    return <p className="comparison-fallback">{run.comparisonSummary}</p>;
  }
  return (
    <ul className="comparison-points">
      {run.comparisonPoints.map((point) => (
        <li key={point.label}>
          <strong>{point.label}</strong>
          <span>{point.text}</span>
        </li>
      ))}
    </ul>
  );
}
