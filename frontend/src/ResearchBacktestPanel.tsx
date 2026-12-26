import { useState } from "react";
import type { FormEvent } from "react";
import "./research-backtest.css";

type BacktestResult = {
  status: string;
  initial_nav: number;
  final_nav: number;
  total_return: number;
  annualized_return: number;
  annualized_volatility: number;
  maximum_drawdown: number;
  total_transaction_costs: number;
  trade_count: number;
  equity_curve: Array<{ timestamp: string; nav: number }>;
  order_submission: boolean;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function ResearchBacktestPanel() {
  const [requestJson, setRequestJson] = useState("");
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    setReport(null);
    let request: unknown;
    try { request = JSON.parse(requestJson); }
    catch { setError("JSON ورودی بک‌تست معتبر نیست."); return; }
    if (!request || typeof request !== "object" || Array.isArray(request)) {
      setError("ورودی باید یک شیء JSON باشد.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/backtest/research-preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body.backtest as BacktestResult);
      setReport(body.report as Record<string, unknown>);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setLoading(false); }
  }

  return <section className="research-backtest" dir="rtl" lang="fa">
    <header>
      <h2>موتور بک‌تست پژوهشی</h2>
      <p>سیگنال روی کندل فعلی و اجرای شبیه‌سازی‌شده در بازگشایی کندل بعدی؛ هزینه معامله، لغزش و اثر بازار فقط با فرض‌های صریح ورودی.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="research-backtest-json">داده کندل و سیگنال JSON</label>
      <textarea id="research-backtest-json" rows={14} value={requestJson}
        onChange={event => setRequestJson(event.target.value)} spellCheck={false}
        placeholder='{"bars":[...],"signals":[...],"initial_nav":1000000,"fee_bps":10,"slippage_bps":5,"price_basis":"raw"}' />
      <button type="submit" disabled={loading || !requestJson.trim()}>{loading ? "در حال شبیه‌سازی…" : "اجرای بک‌تست پژوهشی"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>وضعیت: {result.status}</h3>
      <div className="research-backtest-grid">
        <p>ارزش اولیه: {result.initial_nav.toLocaleString("fa-IR")}</p>
        <p>ارزش نهایی: {result.final_nav.toLocaleString("fa-IR")}</p>
        <p>بازده کل: {(result.total_return * 100).toFixed(2)}٪</p>
        <p>بازده سالانه‌شده: {(result.annualized_return * 100).toFixed(2)}٪</p>
        <p>نوسان سالانه: {(result.annualized_volatility * 100).toFixed(2)}٪</p>
        <p>افت بیشینه: {(result.maximum_drawdown * 100).toFixed(2)}٪</p>
        <p>هزینه شبیه‌سازی: {result.total_transaction_costs.toLocaleString("fa-IR")}</p>
        <p>تعداد بازتنظیم: {result.trade_count}</p>
      </div>
      <h3>منحنی ارزش شبیه‌سازی</h3>
      <pre>{JSON.stringify(result.equity_curve, null, 2)}</pre>
      <h3>گزارش ریسک و فرض‌ها</h3>
      <pre>{JSON.stringify(report, null, 2)}</pre>
      <p>ارسال سفارش واقعی: {String(result.order_submission)} — اتصال کارگزاری: غیرفعال</p>
    </section>}
    <p>این ابزار صرفاً بک‌تست پژوهشی است و به کارگزاری یا صرافی متصل نمی‌شود.</p>
  </section>;
}
