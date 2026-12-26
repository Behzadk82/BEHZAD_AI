import { useEffect, useState } from "react";
import { ModelHealthDashboard } from "./ModelHealthDashboard";
import "./model-health.css";

type ModelHealth = {
  modelId: string;
  version: string;
  status: string;
  lastEvaluatedAt?: string;
  metrics: Record<string, number | null>;
  alerts: Array<{ type: string; severity: "normal" | "warning" | "critical"; feature?: string }>;
};

/** Reads model telemetry persisted by the central SQLite-backed Stage 08 API. */
export function ModelHealthDashboardContainer() {
  const [models, setModels] = useState<ModelHealth[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${apiBase.replace(/\/$/, "")}/models`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error(`API returned HTTP ${response.status}`);
        return response.json();
      })
      .then((payload) => {
        if (!payload || !Array.isArray(payload.models)) {
          throw new Error("Model API response does not contain a models array");
        }
        setModels(payload.models);
      })
      .catch((cause: unknown) => {
        if (cause instanceof Error && cause.name !== "AbortError") setError(cause.message);
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [apiBase]);

  if (loading) return <p role="status">Loading model telemetry…</p>;
  if (error) return <p role="alert">Model API unavailable: {error}</p>;
  return <ModelHealthDashboard models={models} />;
}
