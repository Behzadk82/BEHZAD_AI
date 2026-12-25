import { useState } from "react";
import type { FormEvent } from "react";
import "./observability-panel.css";

type Preview = {
  readiness: { status: string; missing_required_components: string[]; unavailable_required_components: string[]; degraded_required_components: string[] };
  alerts: { firing_count: number; no_data_count: number; alerts: Array<Record<string, unknown>> };
  event: { event_name: string; severity: string; details: Record<string, unknown>; event_hash: string };
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function ObservabilityPanel() {
  const [previewJson, setPreviewJson] = useState("");
  const [metricJson, setMetricJson] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [metrics, setMetrics] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submitPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPreview(null);
    let request: unknown;
    try { request = JSON.parse(previewJson); }
    catch { setError("JSON پایش و سلامت معتبر نیست."); return; }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/observability/preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setPreview(body as Preview);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setLoading(false); }
  }

  async function recordMetric(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    let request: unknown;
    try { request = JSON.parse(metricJson); }
    catch { setError("JSON متریک معتبر نیست."); return; }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/observability/metrics/record`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      const snapshotResponse = await fetch(`${apiBase.replace(/\/$/, "")}/observability/metrics`);
      const snapshot = await snapshotResponse.json();
      setMetrics(snapshot.metrics);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setLoading(false); }
  }

  return <section className="observability-panel" dir="rtl" lang="fa">
    <header>
      <h2>پایش عملیاتی، سلامت و هشدارها</h2>
      <p>ثبت رویداد ساختاریافته با حذف اسرار، متریک‌های حافظه‌ای، ارزیابی آمادگی مؤلفه‌ها و هشدارهای آستانه‌ای.</p>
    </header>
    <section>
      <h3>ارزیابی سلامت و هشدار</h3>
      <form onSubmit={submitPreview}>
        <label htmlFor="observability-preview-json">درخواست JSON</label>
        <textarea id="observability-preview-json" rows={10} value={previewJson}
          onChange={event => setPreviewJson(event.target.value)} spellCheck={false}
          placeholder='{"components":{"api":"HEALTHY","database":"HEALTHY"},"required_components":["api","database"],"metric_values":{"error_rate":0.1},"alert_rules":[...],"details":{"api_key":"redacted"}}' />
        <button type="submit" disabled={loading || !previewJson.trim()}>{loading ? "در حال ارزیابی…" : "ارزیابی سلامت و هشدارها"}</button>
      </form>
      {preview && <div aria-live="polite">
        <h4>آمادگی سیستم: {preview.readiness.status}</h4>
        <p>مؤلفه‌های مفقود: {preview.readiness.missing_required_components.join("، ") || "ندارد"}</p>
        <p>هشدارهای فعال: {preview.alerts.firing_count} | بدون داده: {preview.alerts.no_data_count}</p>
        <pre>{JSON.stringify(preview.alerts.alerts, null, 2)}</pre>
        <h4>رویداد ساختاریافته و پاک‌سازی‌شده</h4>
        <pre>{JSON.stringify(preview.event, null, 2)}</pre>
      </div>}
    </section>
    <section>
      <h3>ثبت متریک در حافظه فرایند</h3>
      <form onSubmit={recordMetric}>
        <label htmlFor="observability-metric-json">درخواست JSON</label>
        <textarea id="observability-metric-json" rows={4} value={metricJson}
          onChange={event => setMetricJson(event.target.value)} spellCheck={false}
          placeholder='{"metric_type":"counter","name":"api_requests_total","value":1,"labels":{"component":"api"}}' />
        <button type="submit" disabled={loading || !metricJson.trim()}>{loading ? "در حال ثبت…" : "ثبت و مشاهده متریک"}</button>
      </form>
      {metrics && <pre>{JSON.stringify(metrics, null, 2)}</pre>}
    </section>
    {error && <p role="alert">{error}</p>}
    <p>این پایش فعلاً process-local است؛ probe زنده، ذخیره دائمی و ارسال اعلان فعال نیست.</p>
  </section>;
}
