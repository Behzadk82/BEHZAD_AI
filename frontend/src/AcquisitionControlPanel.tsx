import { useState } from "react";
import type { FormEvent } from "react";
import "./acquisition-control.css";

type ControlPlan = {
  schedule: { planned_source_count: number; due_source_count: number; deferred_source_count: number; items: Array<Record<string, unknown>>; deferred: Array<Record<string, unknown>> };
  retry_plans: Record<string, { retry: boolean; delay_seconds: number; reason: string }>;
  reconciliation: { status: string; issues: string[] } | null;
  network_calls: number;
  database_writes: number;
  order_execution: boolean;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function AcquisitionControlPanel() {
  const [requestJson, setRequestJson] = useState("");
  const [result, setResult] = useState<ControlPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let request: unknown;
    try {
      request = JSON.parse(requestJson);
    } catch {
      setError("JSON ورودی معتبر نیست.");
      return;
    }
    if (!request || typeof request !== "object" || Array.isArray(request)) {
      setError("ورودی باید یک شیء JSON باشد.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/data/acquisition-control-plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body.plan as ControlPlan);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "ارتباط با API برقرار نشد.");
    } finally {
      setLoading(false);
    }
  }

  return <section className="acquisition-control" dir="rtl" lang="fa">
    <header>
      <h2>کنترل چرخه دریافت و تطبیق داده</h2>
      <p>زمان‌بندی، سیاست retry، checkpoint و تطبیق تعداد رکوردها؛ فقط برنامه‌ریزی و بدون اجرای شبکه یا ثبت پایدار.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="acquisition-control-json">درخواست برنامه‌ریزی JSON</label>
      <textarea id="acquisition-control-json" rows={12} value={requestJson}
        onChange={event => setRequestJson(event.target.value)} spellCheck={false}
        placeholder='{"definitions":[...],"last_attempts":{},"now":"...","prior_failures":{},"reconciliation":{...}}' />
      <button type="submit" disabled={loading || !requestJson.trim()}>{loading ? "در حال برنامه‌ریزی…" : "ساخت برنامه کنترل دریافت"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>منابع آماده زمان‌بندی: {result.schedule.due_source_count}</h3>
      <p>برنامه‌ریزی‌شده: {result.schedule.planned_source_count} | به‌تعویق‌افتاده: {result.schedule.deferred_source_count}</p>
      <h3>تصمیم‌های Retry</h3>
      <pre>{JSON.stringify(result.retry_plans, null, 2)}</pre>
      <h3>تطبیق دریافت و ذخیره‌سازی</h3>
      <p>{result.reconciliation?.status ?? "بدون داده تطبیق"}</p>
      {result.reconciliation?.issues?.length ? <ul>{result.reconciliation.issues.map((item, index) => <li key={index}>{item}</li>)}</ul> : null}
      <p>فراخوانی شبکه: {result.network_calls} | نوشتن پایگاه داده: {result.database_writes} | سفارش واقعی: {String(result.order_execution)}</p>
    </section>}
  </section>;
}
