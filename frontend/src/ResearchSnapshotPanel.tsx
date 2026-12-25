import { useState } from "react";
import type { FormEvent } from "react";
import "./research-snapshot.css";

type ApiResponse = {
  schema_version: string;
  data: {
    status: string;
    research_input_gate: string;
    verification_status: string;
    coverage: Record<string, unknown>;
    report: { sections: Record<string, { status: string; payload?: unknown; issues?: string[] }> };
    limitations: string[];
  };
  meta: { read_only: boolean; order_execution: boolean };
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function ResearchSnapshotPanel() {
  const [payload, setPayload] = useState("");
  const [result, setResult] = useState<ApiResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(payload);
    } catch {
      setError("ساختار JSON معتبر نیست.");
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      setError("ورودی باید یک شیء JSON باشد.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/research/snapshot`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(parsed),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body as ApiResponse);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "ارتباط با API برقرار نشد.");
    } finally {
      setLoading(false);
    }
  }

  return <main className="research-snapshot" dir="rtl" lang="fa">
    <header>
      <h1>تحلیل یکپارچه نماد</h1>
      <p>تکنیکال، بنیادی، رویدادمحور و ارزیابی مدل در یک گزارش پژوهشی</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="research-input">ورودی JSON شامل instrument_id، as_of، bars و financial_records</label>
      <textarea id="research-input" value={payload} onChange={event => setPayload(event.target.value)}
        rows={12} spellCheck={false} placeholder={'{"instrument_id":"...","as_of":"2026-01-01T12:00:00Z","title":"...","bars":[...],"financial_records":[...]}'}/>
      <button type="submit" disabled={loading || !payload.trim()}>{loading ? "در حال تحلیل…" : "ساخت گزارش پژوهشی"}</button>
    </form>
    {error && <p role="alert" className="research-error">{error}</p>}
    {result && <section aria-live="polite">
      <h2>وضعیت گزارش: {result.data.status}</h2>
      <p>دروازه داده: {result.data.research_input_gate}</p>
      <p>اعتبارسنجی مستقل: {result.data.verification_status}</p>
      <p>پوشش: {JSON.stringify(result.data.coverage)}</p>
      <h3>بخش‌های گزارش</h3>
      {Object.entries(result.data.report.sections).map(([name, section]) =>
        <article key={name}>
          <h4>{name}</h4>
          <strong>{section.status}</strong>
          {section.issues?.length ? <p>{section.issues.join("، ")}</p> : null}
          {section.payload ? <pre>{JSON.stringify(section.payload, null, 2)}</pre> : null}
        </article>
      )}
      <h3>محدودیت‌ها</h3>
      <ul>{result.data.limitations.map(item => <li key={item}>{item}</li>)}</ul>
      <p>فقط خواندنی: {String(result.meta.read_only)} | اجرای سفارش: {String(result.meta.order_execution)}</p>
    </section>}
    <p className="research-note">گزارش پژوهشی است؛ تأیید منبع، صحت داده و اعتبار مستقل هنوز باید جداگانه انجام شود. این پنل سفارش واقعی ثبت نمی‌کند.</p>
  </main>;
}
