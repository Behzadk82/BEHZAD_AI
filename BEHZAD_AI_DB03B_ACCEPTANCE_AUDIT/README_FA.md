# DB-03B — ممیزی پذیرش داده خام بازار

این بسته فقط‌خواندنی است و هیچ داده یا Schema را تغییر نمی‌دهد. درخواست شبکه ندارد.
هدف آن بررسی Batchها، تعداد رکوردها، پوشش شناسه ابزار، هشدارهای زمان و یکپارچگی SQLite پس از DB-03 است.

## اجرا در Termux
```bash
cd /storage/emulated/0/Download/BEHZAD_AI
unzip -o /storage/emulated/0/Download/BEHZAD_AI_DB03B_ACCEPTANCE_AUDIT.zip
python BEHZAD_AI_DB03B_ACCEPTANCE_AUDIT/audit_db03_acceptance.py --db database/behzad_ai.sqlite3
```

گزارش JSON در `PROJECT_CONTROL/DB_AUDITS/` ساخته می‌شود.
این ممیزی پذیرش را خودکار اعلام نمی‌کند؛ خروجی باید با معیارهای سند مادر بررسی شود.
