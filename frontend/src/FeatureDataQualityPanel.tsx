import { useState } from "react";
import type { FormEvent } from "react";
import "./feature-data-quality.css";

type QualityResult = {
  status: string;
  record_count: number;
  staged_count: number;
  quarantined_count: number;
  dimensions: Record<string, number | null>;
  quarantine: Array<{ record_index: number; reason_codes: string[] }>;
};

type SnapshotResult = {
  status: string;
  as_of: string;
  records: Array<Record<string, unknown>>;
  excluded_count: number;
  quarantined_count: number;
  conflict_count: number;
  snapshot_hash: string;
  future_records_used: boolean;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function FeatureDataQualityPanel() {
  const [qualityJson, setQualityJson] = useState("");
  const [snapshotJson, setSnapshotJson] = useState("");
  const [quality, setQuality] = useState<QualityResult | null>(null);
  const [snapshot, setSnapshot] = useState<SnapshotResult | null>(null);
  const [qualityError, setQualityError] = useState<string | null>(null);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);
  const [qualityLoading, setQualityLoading] = useState(false);
  const [snapshotLoading, setSnapshotLoading] = useState(false);

  async function submitQuality(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setQualityError(null);
    setQuality(null);
    let request: unknown;
    try { request = JSON.parse(qualityJson); }
    catch { setQualityError("JSON پروفایل کیفیت معتبر نیست."); return; }
    setQualityLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/data/quality-profile`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setQuality(body.profile as QualityResult);
    } catch (cause) {
      setQualityError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setQualityLoading(false); }
  }

  async function submitSnapshot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSnapshotError(null);
    setSnapshot(null);
    let request: unknown;
    try { request = JSON.parse(snapshotJson); }
    catch { setSnapshotError("JSON اسنپ‌شات نقطه‌درزمان معتبر نیست."); return; }
    setSnapshotLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/data/feature-snapshot/preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setSnapshot(body.snapshot as SnapshotResult);
    } catch (cause) {
      setSnapshotError(cause instanceof Error ? cause.message : "خطای ارتباط با API.");
    } finally { setSnapshotLoading(false); }
  }

  return <section className="feature-data-quality" dir="rtl" lang="fa">
    <header>
      <h2>کیفیت داده و اسنپ‌شات نقطه‌درزمان</h2>
      <p>کنترل کامل‌بودن، صحت، یکتایی و lineage؛ انتخاب فقط داده‌ای که تا زمان as-of واقعاً در دسترس بوده است.</p>
    </header>
    <section>
      <h3>پروفایل کیفیت داده</h3>
      <form onSubmit={submitQuality}>
        <label htmlFor="quality-profile-json">درخواست JSON</label>
        <textarea id="quality-profile-json" rows={8} value={qualityJson} onChange={event => setQualityJson(event.target.value)} spellCheck={false}
          placeholder='{"records":[...],"required_fields":["instrument_id","source_id","observed_at","raw_hash"],"now":"...","freshness_sla_hours":24}' />
        <button type="submit" disabled={qualityLoading || !qualityJson.trim()}>{qualityLoading ? "در حال ارزیابی…" : "محاسبه پروفایل کیفیت"}</button>
      </form>
      {qualityError && <p role="alert">{qualityError}</p>}
      {quality && <div aria-live="polite">
        <h4>وضعیت: {quality.status}</h4>
        <p>کل: {quality.record_count} | آماده: {quality.staged_count} | قرنطینه: {quality.quarantined_count}</p>
        <pre>{JSON.stringify(quality.dimensions, null, 2)}</pre>
        <ul>{quality.quarantine.map(item => <li key={item.record_index}>ردیف {item.record_index}: {item.reason_codes.join("، ")}</li>)}</ul>
      </div>}
    </section>
    <section>
      <h3>پیش‌نمایش اسنپ‌شات نقطه‌درزمان</h3>
      <form onSubmit={submitSnapshot}>
        <label htmlFor="pit-snapshot-json">درخواست JSON</label>
        <textarea id="pit-snapshot-json" rows={8} value={snapshotJson} onChange={event => setSnapshotJson(event.target.value)} spellCheck={false}
          placeholder='{"records":[...],"as_of":"2026-12-25T12:00:00Z","identity_fields":["instrument_id","feature_name"]}' />
        <button type="submit" disabled={snapshotLoading || !snapshotJson.trim()}>{snapshotLoading ? "در حال ساخت…" : "ساخت پیش‌نمایش اسنپ‌شات"}</button>
      </form>
      {snapshotError && <p role="alert">{snapshotError}</p>}
      {snapshot && <div aria-live="polite">
        <h4>وضعیت: {snapshot.status}</h4>
        <p>انتخاب‌شده: {snapshot.records.length} | آینده حذف‌شده: {snapshot.excluded_count} | قرنطینه: {snapshot.quarantined_count} | تعارض: {snapshot.conflict_count}</p>
        <p>استفاده از داده آینده: {String(snapshot.future_records_used)}</p>
        <p>هش اسنپ‌شات: <code>{snapshot.snapshot_hash}</code></p>
        <pre>{JSON.stringify(snapshot.records, null, 2)}</pre>
      </div>}
    </section>
    <p>هر دو عملیات پیش‌نمایش فقط در حافظه اجرا می‌شوند؛ هیچ داده‌ای در پایگاه عملیاتی نوشته نمی‌شود.</p>
  </section>;
}
