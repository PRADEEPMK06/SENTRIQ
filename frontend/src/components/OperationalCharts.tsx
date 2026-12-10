import type { PodSummary, WarningEvent } from "../api/types";

const phaseStyles = [
  { key: "running", label: "Running", color: "var(--ok)" },
  { key: "pending", label: "Pending", color: "var(--warning)" },
  { key: "failed", label: "Failed", color: "var(--critical)" },
  { key: "succeeded", label: "Succeeded", color: "var(--accent)" },
  { key: "unknown", label: "Unknown", color: "var(--muted)" },
] as const;

export function PodPhaseChart({ summary }: { summary: PodSummary }) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  const segments = phaseStyles.flatMap((phase) => {
    const value = summary[phase.key];
    if (!summary.total || !value) return [];
    const length = (value / summary.total) * circumference;
    const segment = { ...phase, value, length, offset };
    offset += length;
    return [segment];
  });

  return (
    <section className="chart-card">
      <div className="section-heading">
        <div><p className="eyebrow">WORKLOADS</p><h2>Pod phase distribution</h2></div>
        <span className="chart-caption">Live cluster snapshot</span>
      </div>
      {!summary.total ? <p className="empty-state">No pod phase data is available.</p> : (
        <div className="donut-layout">
          <svg className="donut-chart" viewBox="0 0 140 140" role="img" aria-label="Pod phase distribution">
            <circle className="donut-track" cx="70" cy="70" r={radius} />
            {segments.map((segment) => (
              <circle
                key={segment.key}
                cx="70"
                cy="70"
                r={radius}
                fill="none"
                stroke={segment.color}
                strokeWidth="17"
                strokeDasharray={`${segment.length} ${circumference - segment.length}`}
                strokeDashoffset={-segment.offset}
                transform="rotate(-90 70 70)"
              />
            ))}
            <text className="donut-total" x="70" y="67">{summary.total}</text>
            <text className="donut-label" x="70" y="84">PODS</text>
          </svg>
          <ul className="chart-legend">
            {phaseStyles.map((phase) => (
              <li key={phase.key}>
                <span className="legend-dot" style={{ backgroundColor: phase.color }} />
                <span>{phase.label}</span>
                <strong>{summary[phase.key]}</strong>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

interface WarningGroup {
  namespace: string;
  occurrences: number;
  samples: string[];
}

export function WarningBreakdown({ events }: { events: WarningEvent[] }) {
  const groups = new Map<string, WarningGroup>();
  for (const event of events) {
    const namespace = event.namespace || "cluster";
    const group = groups.get(namespace) ?? { namespace, occurrences: 0, samples: [] };
    group.occurrences += event.count;
    if (event.message && !group.samples.includes(event.message)) group.samples.push(event.message);
    groups.set(namespace, group);
  }
  const rows = [...groups.values()].sort((left, right) => right.occurrences - left.occurrences);
  const maximum = rows[0]?.occurrences ?? 0;

  return (
    <section className="chart-card">
      <div className="section-heading">
        <div><p className="eyebrow">EVENTS</p><h2>Warnings by namespace</h2></div>
        <span className="chart-caption">{events.length} event records</span>
      </div>
      {!rows.length ? <p className="empty-state">No warning events in this snapshot.</p> : (
        <div className="warning-breakdown">
          {rows.map((row) => (
            <div className="warning-breakdown-row" key={row.namespace}>
              <div className="warning-breakdown-label">
                <strong>{row.namespace}</strong>
                <span>{row.occurrences} {row.occurrences === 1 ? "occurrence" : "occurrences"}</span>
              </div>
              <div className="warning-bar-track" aria-hidden="true">
                <span style={{ width: `${(row.occurrences / maximum) * 100}%` }} />
              </div>
              {row.samples.slice(0, 2).map((sample) => <small key={sample}>{sample}</small>)}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
