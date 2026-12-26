import { useState } from "react";
import type { FormEvent } from "react";
import "./source-staging.css";

type StagingResult = {
  status: string;
  received_count: number;
  staged_count: number;
  quarantined_count: number;
  staged_records: Array<Record<string, unknown>>;
  quarantine: Array<{ record_index: number; reason_codes: string[]; raw_payload: unknown }>;
  mapping_version: string;
  source_payload_preserved: boolean;
  missing_metadata_inferred: boolean;
};

const apiBase = (import.meta as any).env?.VITE_BEHZAD_AI_API_BASE ?? "";

export function SourceStagingPanel() {
  const [envelope, setEnvelope] = useState("");
  const [mapping, setMapping] = useState('{"instrument_id":"insCode","observed_at":"timestamp"}');
  const [mappingVersion, setMappingVersion] = useState("operator-mapping-v1");
  const [recordPath, setRecordPath] = useState("");
  const [result, setResult] = useState<StagingResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    let parsedEnvelope: unknown;
    let parsedMapping: unknown;
    try {
      parsedEnvelope = JSON.parse(envelope);
      parsedMapping = JSON.parse(mapping);
    } catch {
      setError("JSON پاکت دریافت یا نگاشت فیلدها معتبر نیست.");
      return;
    }
    if (!parsedEnvelope || typeof parsedEnvelope !== "object" || Array.isArray(parsedEnvelope) ||
        !parsedMapping || typeof parsedMapping !== "object" || Array.isArray(parsedMapping)) {
      setError("پاکت دریافت و نگاشت باید هر دو شیء JSON باشند.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch(`${apiBase.replace(/\/$/, "")}/data/stage-preview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          envelope: parsedEnvelope,
          field_mapping: parsedMapping,
          mapping_version: mappingVersion,
          record_path: recordPath.trim() || null,
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail ?? `خطای API: ${response.status}`);
      setResult(body.staging as StagingResult);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "ارتباط با API برقرار نشد.");
    } finally {
      setLoading(false);
    }
  }

  return <section className="source-staging" dir="rtl" lang="fa">
    <header>
      <h2>پیش‌نمایش دریافت خام و مرحله‌بندی داده</h2>
      <p>نگاشت صریح، کنترل کیفیت، قرنطینه رکوردهای نامعتبر و حفظ payload اصلی؛ بدون ذخیره‌سازی.</p>
    </header>
    <form onSubmit={submit}>
      <label htmlFor="source-envelope">پاکت خام منبع JSON</label>
      <textarea id="source-envelope" rows={8} value={envelope}
        onChange={event => setEnvelope(event.target.value)} spellCheck={false}
        placeholder='{"status":"captured","source_id":"...","payload_hash":"...","payload":{"rows":[...]}}' />
      <label htmlFor="source-mapping">نگاشت canonical JSON</label>
      <textarea id="source-mapping" rows={5} value={mapping}
        onChange={event => setMapping(event.target.value)} spellCheck={false} />
      <label htmlFor="mapping-version">نسخه نگاشت</label>
      <input id="mapping-version" value={mappingVersion} onChange={event => setMappingVersion(event.target.value)} />
      <label htmlFor="record-path">مسیر آرایه رکوردها (اختیاری)</label>
      <input id="record-path" value={recordPath} onChange={event => setRecordPath(event.target.value)} placeholder="data.rows" />
      <button type="submit" disabled={loading || !envelope.trim() || !mappingVersion.trim()}>{loading ? "در حال مرحله‌بندی…" : "اجرای پیش‌نمایش مرحله‌بندی"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-live="polite">
      <h3>وضعیت: {result.status}</h3>
      <p>دریافت‌شده: {result.received_count} | آماده: {result.staged_count} | قرنطینه: {result.quarantined_count}</p>
      <p>حفظ داده خام: {String(result.source_payload_preserved)} | استنتاج فراداده مفقود: {String(result.missing_metadata_inferred)}</p>
      <h3>دلایل قرنطینه</h3>
      <ul>{result.quarantine.map(item => <li key={item.record_index}>ردیف {item.record_index}: {item.reason_codes.join("، ")}</li>)}</ul>
      <h3>رکوردهای آماده</h3>
      <pre>{JSON.stringify(result.staged_records, null, 2)}</pre>
    </section>}
    <p>این پنل فقط پیش‌نمایش می‌سازد. ثبت پایدار باید از درگاه مرکزی موجود و پس از بررسی اپراتور انجام شود.</p>
  </section>;
}
