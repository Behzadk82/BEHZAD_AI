import React from "react";

type Alert = { type: string; severity: "normal" | "warning" | "critical"; feature?: string };
type ModelHealth = {
  modelId: string; version: string; status: string; lastEvaluatedAt?: string;
  lastMonitoredAt?: string; lifecycleStatus?: string; isActiveResearchChampion?: boolean;
  releaseGate?: { status?: string; reasons?: string[] } | null;
  featureDrift?: { status?: string; feature_count?: number } | null;
  metrics: Record<string, number | null>; alerts: Alert[];
};

/** Presentational component only. Data is supplied by the future BEHZAD_AI API adapter. */
export function ModelHealthDashboard({ models }: { models: ModelHealth[] }) {
  const alertCount = models.reduce((n, m) => n + m.alerts.filter(a => a.severity !== "normal").length, 0);
  return <main className="behzad-ml-dashboard">
    <header><h1>BEHZAD_AI · Model Health</h1><p>AI/ML lifecycle monitoring</p></header>
    <section className="summary" aria-label="Summary">
      <article><span>Models</span><strong>{models.length}</strong></article>
      <article><span>Active alerts</span><strong>{alertCount}</strong></article>
    </section>
    <section aria-label="Models">
      {models.map(model => <article className="model-card" key={`${model.modelId}:${model.version}`}>
        <div className="model-heading"><h2>{model.modelId}</h2><span>{model.version}</span><b>{model.status}</b></div>
        <p>Research lifecycle: {model.lifecycleStatus ?? "no_research_champion"}{model.isActiveResearchChampion ? " · active research champion" : ""}</p>
        {model.releaseGate && <p>Latest release gate: {model.releaseGate.status ?? "unknown"}{model.releaseGate.reasons?.length ? ` · ${model.releaseGate.reasons.join(", ")}` : ""}</p>}
        {model.featureDrift && <p>Feature drift: {model.featureDrift.status ?? "unknown"} · {model.featureDrift.feature_count ?? 0} features</p>}
        <dl>{Object.entries(model.metrics).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value == null ? "—" : Number(value).toFixed(4)}</dd></div>)}</dl>
        <ul>{model.alerts.map((alert, i) => <li key={`${alert.type}:${i}`} data-severity={alert.severity}>{alert.severity}: {alert.type}{alert.feature ? ` · ${alert.feature}` : ""}</li>)}</ul>
        <small>Evaluated: {model.lastEvaluatedAt ?? "unavailable"} · Monitored: {model.lastMonitoredAt ?? "unavailable"}</small>
      </article>)}
      {models.length === 0 && <p>No model telemetry supplied. Connect the BEHZAD_AI API in the integration phase.</p>}
    </section>
  </main>;
}
