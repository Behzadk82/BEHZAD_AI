import { useState } from "react";
import type { FormEvent } from "react";
import "./portfolio-research-risk.css";

type RiskPreview = {
  covariance: { assets: string[]; observations: number; shrinkage: number; positive_semidefinite: boolean };
  risk_budget_allocation: { weights: Record<string, number>; converged: boolean; status: string } | null;
  risk_contributions: { portfolio_volatility: number; risk_contribution_check: boolean; assets: Array<{ asset: string; weight: number; risk_contribution_share: number }> } | null;
  constraint_validation: { status: string; violations: string[] } | null;
  stress_scenarios: { scenarios: Record<string, { portfolio_shock: number; pnl: number; stressed_value: number }> } | null;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function PortfolioResearchRiskPanel() {
  const [requestJson, setRequestJson] = useState("");
  const [result, setResult] = useState<RiskPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let request: unknown;
    try { request = JSON.parse(requestJson); }
    catch { setError("JSON ورودی ریسک پرتفوی معتبر نیست."); return; }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/portfolio/research-risk-preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body as RiskPreview);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setLoading(false); }
  }

  return <section className="portfolio-research-risk" dir="rtl" lang="fa">
    <header>
      <h2>ساخت پرتفوی پژوهشی و کنترل ریسک</h2>
      <p>برآورد کوواریانس، سهم ریسک، بودجه ریسک، محدودیت وزن و سناریوهای تنش؛ بدون ارسال سفارش.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="portfolio-research-risk-json">داده بازده، وزن و سناریو JSON</label>
      <textarea id="portfolio-research-risk-json" rows={14} value={requestJson}
        onChange={event => setRequestJson(event.target.value)} spellCheck={false}
        placeholder='{"returns":{"A":[...],"B":[...]},"weights":{"A":0.6,"B":0.4},"risk_budgets":{"A":0.5,"B":0.5},"scenarios":{"market_down":{"A":-0.2,"B":-0.1}},"portfolio_value":1000000}' />
      <button type="submit" disabled={loading || !requestJson.trim()}>{loading ? "در حال محاسبه…" : "محاسبه ریسک پرتفوی"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>کوواریانس</h3>
      <p>تعداد مشاهدات: {result.covariance.observations} | Shrinkage: {result.covariance.shrinkage} | PSD: {String(result.covariance.positive_semidefinite)}</p>
      {result.risk_budget_allocation && <><h3>تخصیص بودجه ریسک: {result.risk_budget_allocation.status}</h3><pre>{JSON.stringify(result.risk_budget_allocation.weights, null, 2)}</pre></>}
      {result.risk_contributions && <><h3>سهم ریسک: نوسان پرتفوی {result.risk_contributions.portfolio_volatility.toFixed(6)}</h3><pre>{JSON.stringify(result.risk_contributions.assets, null, 2)}</pre></>}
      {result.constraint_validation && <><h3>محدودیت‌ها: {result.constraint_validation.status}</h3><ul>{result.constraint_validation.violations.map((item, index) => <li key={index}>{item}</li>)}</ul></>}
      {result.stress_scenarios && <><h3>سناریوهای تنش</h3><pre>{JSON.stringify(result.stress_scenarios.scenarios, null, 2)}</pre></>}
    </section>}
    <p>خروجی فقط پژوهشی است؛ این پنل سفارش معاملاتی تولید یا ارسال نمی‌کند.</p>
  </section>;
}
