import { useState } from "react";
import type { FormEvent } from "react";
import "./virtual-paper-trading.css";

type VirtualSimulation = {
  status: string;
  turnover?: number;
  fills: Array<{ status: string; event?: { instrument_id: string; side: string; quantity: number; price: number; fee: number } }>;
  portfolio_before: { cash: number; positions: Record<string, number>; ledger_hash: string };
  portfolio_after: { cash: number; positions: Record<string, number>; ledger_hash: string };
  reconciliation: { status: string; chain: { status: string }; cash_reconciled: boolean; positions_reconciled: boolean };
  real_order_submission: boolean;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function VirtualPaperTradingPanel() {
  const [requestJson, setRequestJson] = useState("");
  const [result, setResult] = useState<VirtualSimulation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let request: unknown;
    try { request = JSON.parse(requestJson); }
    catch { setError("JSON ورودی شبیه‌سازی معتبر نیست."); return; }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/paper-trading/virtual-simulation`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult({ ...(body.simulation as VirtualSimulation), reconciliation: body.reconciliation });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setLoading(false); }
  }

  return <section className="virtual-paper-trading" dir="rtl" lang="fa">
    <header>
      <h2>پرتفوی مجازی و شبیه‌سازی معاملات کاغذی</h2>
      <p>تخصیص وزن در زمان کندل بعدی، محاسبه کارمزد و لغزش، ثبت fill مجازی و تطبیق دفترکل؛ بدون اتصال به کارگزاری یا صرافی.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="virtual-paper-json">سرمایه مجازی، قیمت کندل بعدی و وزن هدف JSON</label>
      <textarea id="virtual-paper-json" rows={14} value={requestJson}
        onChange={event => setRequestJson(event.target.value)} spellCheck={false}
        placeholder='{"starting_cash":1000000,"currency":"IRR","target_weights":{"A":0.5,"CASH":0.5},"next_bar_prices":{"A":100},"signal_at":"...","execution_at":"...","fee_bps":10,"slippage_bps":5}' />
      <button type="submit" disabled={loading || !requestJson.trim()}>{loading ? "در حال شبیه‌سازی…" : "اجرای شبیه‌سازی مجازی"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>وضعیت: {result.status}</h3>
      <p>گردش پرتفوی: {result.turnover?.toFixed(4) ?? "—"}</p>
      <h3>Fillهای مجازی</h3>
      <pre>{JSON.stringify(result.fills, null, 2)}</pre>
      <h3>وضعیت پیش از شبیه‌سازی</h3>
      <pre>{JSON.stringify(result.portfolio_before, null, 2)}</pre>
      <h3>وضعیت پس از شبیه‌سازی</h3>
      <pre>{JSON.stringify(result.portfolio_after, null, 2)}</pre>
      <h3>تطبیق دفترکل: {result.reconciliation?.status}</h3>
      <p>زنجیره هش: {result.reconciliation?.chain?.status}</p>
      <p>ارسال سفارش واقعی: {String(result.real_order_submission)}</p>
    </section>}
    <p>دفترکل این API فقط در حافظه درخواست نگهداری می‌شود و پس از پایان درخواست ماندگار نیست.</p>
  </section>;
}
