import { useState } from "react";
import type { FormEvent } from "react";
import "./strategy-research.css";

type StrategyPreview = {
  strategy: {
    status: string;
    snapshots: Array<{ signal_at: string; weights: Record<string, number>; active_instruments: string[]; cash_weight: number }>;
    excluded_future_signal_ids: string[];
    signal_count: number;
    order_submission: boolean;
  };
  backtest_adapter: { signals: Array<{ signal_at: string; weights: Record<string, number> }>; execution_timing: string };
  attribution: Record<string, unknown> | null;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function StrategyResearchPanel() {
  const [requestJson, setRequestJson] = useState("");
  const [result, setResult] = useState<StrategyPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let request: unknown;
    try { request = JSON.parse(requestJson); }
    catch { setError("JSON ورودی استراتژی معتبر نیست."); return; }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/strategy/research-preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body as StrategyPreview);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setLoading(false); }
  }

  return <section className="strategy-research" dir="rtl" lang="fa">
    <header>
      <h2>موتور استراتژی پژوهشی</h2>
      <p>اعتبارسنجی سیگنال مدل، آستانه ورود/خروج، نگهداری وجه نقد و تبدیل وزن‌ها به ورودی بک‌تست با اجرای کندل بعدی.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="strategy-research-json">سیگنال‌ها و تنظیمات JSON</label>
      <textarea id="strategy-research-json" rows={14} value={requestJson}
        onChange={event => setRequestJson(event.target.value)} spellCheck={false}
        placeholder='{"signals":[...],"universe":["A","B","CASH"],"cash_instrument_id":"CASH","entry_threshold":0.65,"exit_threshold":0.45,"max_positions":5,"max_weight":0.4,"as_of":"..."}' />
      <button type="submit" disabled={loading || !requestJson.trim()}>{loading ? "در حال ارزیابی…" : "ساخت وزن‌های استراتژی"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>وضعیت: {result.strategy.status}</h3>
      <p>سیگنال‌های پذیرفته‌شده: {result.strategy.signal_count} | سیگنال‌های آینده حذف‌شده: {result.strategy.excluded_future_signal_ids.length}</p>
      <h3>وزن‌های هدف و وجه نقد</h3>
      <pre>{JSON.stringify(result.strategy.snapshots, null, 2)}</pre>
      <h3>ورودی آماده بک‌تست</h3>
      <p>زمان اجرا: {result.backtest_adapter.execution_timing}</p>
      <pre>{JSON.stringify(result.backtest_adapter.signals, null, 2)}</pre>
      {result.attribution && <><h3>انتساب بازده به مدل و استراتژی</h3><pre>{JSON.stringify(result.attribution, null, 2)}</pre></>}
      <p>ارسال سفارش واقعی: {String(result.strategy.order_submission)}</p>
    </section>}
    <p>این بخش فقط برای پژوهش و بک‌تست است و هیچ سفارش واقعی تولید یا ارسال نمی‌کند.</p>
  </section>;
}
