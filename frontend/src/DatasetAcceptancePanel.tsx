import { useState } from "react";
import type { FormEvent } from "react";
import "./dataset-acceptance.css";

type AcceptanceResponse = {
  acceptance: {
    status: string;
    promotion_or_training_allowed: boolean;
    sample_count: number;
    feature_count: number;
    reasons: string[];
    evidence: Record<string, boolean>;
  };
  manifest: Record<string, unknown>;
  read_only: boolean;
  persistence: string;
  order_execution: boolean;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function DatasetAcceptancePanel() {
  const [payload, setPayload] = useState("");
  const [sourceAuthorized, setSourceAuthorized] = useState(false);
  const [calendarVerified, setCalendarVerified] = useState(false);
  const [priceBasisVerified, setPriceBasisVerified] = useState(false);
  const [result, setResult] = useState<AcceptanceResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let dataset: unknown;
    try {
      dataset = JSON.parse(payload);
    } catch {
      setError("JSON ورودی معتبر نیست.");
      return;
    }
    if (!dataset || typeof dataset !== "object" || Array.isArray(dataset)) {
      setError("ورودی باید یک شیء JSON شامل داده و فراداده مجموعه‌داده باشد.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/research/dataset-acceptance`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset,
          source_authorized: sourceAuthorized,
          calendar_verified: calendarVerified,
          price_basis_verified: priceBasisVerified,
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body as AcceptanceResponse);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "ارتباط با API برقرار نشد.");
    } finally {
      setLoading(false);
    }
  }

  return <section className="dataset-acceptance" dir="rtl" lang="fa">
    <header>
      <h2>دروازه پذیرش مجموعه‌داده پژوهشی</h2>
      <p>کنترل هویت ابزار، منبع، تقویم، مبنای قیمت، زمان هدف و یکپارچگی هش؛ بدون ذخیره‌سازی ورودی.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="dataset-acceptance-json">مجموعه‌داده JSON</label>
      <textarea id="dataset-acceptance-json" rows={10} value={payload}
        onChange={event => setPayload(event.target.value)} spellCheck={false}
        placeholder='{"instrument_id":"...","source_ids":["..."],"feature_names":["..."],"target_definition":"...","target_horizon_bars":2,"price_basis":"...","X":[...],"y":[...],"feature_times":[...],"target_times":[...],"target_alignment":[...],"dataset_hash":"..."}' />
      <label><input type="checkbox" checked={sourceAuthorized} onChange={event => setSourceAuthorized(event.target.checked)} /> مجوز و معنای منبع بررسی شده است</label>
      <label><input type="checkbox" checked={calendarVerified} onChange={event => setCalendarVerified(event.target.checked)} /> تقویم و معنای timestamp تأیید شده است</label>
      <label><input type="checkbox" checked={priceBasisVerified} onChange={event => setPriceBasisVerified(event.target.checked)} /> مبنای قیمت و تعدیلات تأیید شده است</label>
      <button type="submit" disabled={loading || !payload.trim()}>{loading ? "در حال اعتبارسنجی…" : "اعتبارسنجی مجموعه‌داده"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>نتیجه: {result.acceptance.status}</h3>
      <p>نمونه‌ها: {result.acceptance.sample_count} | ویژگی‌ها: {result.acceptance.feature_count}</p>
      <p>اجازه آموزش/ارتقا: {String(result.acceptance.promotion_or_training_allowed)}</p>
      {result.acceptance.reasons.length > 0 && <ul>{result.acceptance.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
      <h3>مانیفست بازتولیدپذیری</h3>
      <pre>{JSON.stringify(result.manifest, null, 2)}</pre>
      <p>فقط خواندنی: {String(result.read_only)} | ذخیره‌سازی: {result.persistence} | سفارش واقعی: {String(result.order_execution)}</p>
    </section>}
    <p>تیک‌ها صرفاً اعلام اپراتور هستند و جایگزین سند منبع یا راستی‌آزمایی مستقل نیستند.</p>
  </section>;
}
