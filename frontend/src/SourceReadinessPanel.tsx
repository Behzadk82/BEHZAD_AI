import { useState } from "react";
import type { FormEvent } from "react";
import "./source-readiness.css";

type ReadinessResult = {
  status: string;
  source_id: string;
  acquisition_allowed: boolean;
  reasons: string[];
  policy: { status: string; reasons: string[] };
  health: { status: string; success_rate: number | null; freshness_hours: number | null; p50_latency_ms: number | null };
  budget: Record<string, unknown> | null;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function SourceReadinessPanel() {
  const [requestJson, setRequestJson] = useState("");
  const [result, setResult] = useState<ReadinessResult | null>(null);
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
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/data/source-readiness`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body as ReadinessResult);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "ارتباط با API برقرار نشد.");
    } finally {
      setLoading(false);
    }
  }

  return <section className="source-readiness" dir="rtl" lang="fa">
    <header>
      <h2>حاکمیت و آمادگی منابع داده</h2>
      <p>مجوز منبع، دامنه داده، سلامت مشاهده‌شده و بودجه دریافت باید همگی تأیید شوند.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="source-readiness-json">درخواست ارزیابی JSON</label>
      <textarea id="source-readiness-json" rows={12} value={requestJson}
        onChange={event => setRequestJson(event.target.value)} spellCheck={false}
        placeholder='{"definition":{...},"requested_domain":"daily_history","endpoint":"https://...","authorization_reference":"...","terms_reviewed":true,"operator_approved":true,"observations":[...],"budget":{"remaining_requests":10,"remaining_bytes":100000,"remaining_records":1000}}' />
      <button type="submit" disabled={loading || !requestJson.trim()}>{loading ? "در حال ارزیابی…" : "ارزیابی آمادگی منبع"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>وضعیت: {result.status} — {result.source_id}</h3>
      <p>سیاست منبع: {result.policy.status} | سلامت: {result.health.status}</p>
      <p>نرخ موفقیت: {result.health.success_rate ?? "نامشخص"} | تازگی ساعت: {result.health.freshness_hours ?? "نامشخص"} | تأخیر میانه: {result.health.p50_latency_ms ?? "نامشخص"}</p>
      <p>اجازه دریافت: {String(result.acquisition_allowed)}</p>
      <ul>{result.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
    </section>}
    <p>منابع پیش‌فرض TSETMC و جست‌وجوی کدال در وضعیت بررسی باقی می‌مانند؛ نام منبع به‌تنهایی مجوز دریافت ایجاد نمی‌کند.</p>
  </section>;
}
