# DB-03A — تشخیص علت رکوردهای ردشده

این ابزار فقط‌خواندنی است؛ درخواست شبکه نمی‌فرستد و هیچ رکوردی را درج، اصلاح یا حذف نمی‌کند. علت ردهای Batch مرحله DB-03 را از جدول‌های مرکزی استخراج و دسته‌بندی می‌کند.

از ریشه پروژه در Termux اجرا کنید:

```bash
python BEHZAD_AI_DB03A_REJECTION_DIAGNOSTICS/diagnose_rejections.py --db database/behzad_ai.sqlite3 --batch-id 1
```

شناسه Batch را از خروجی DB-03 بردارید. گزارش JSON و Markdown در `PROJECT_CONTROL/DB_AUDITS/` ساخته می‌شود. در خروجی، `quality_issue_groups` علت‌ها را با تعداد و `rejected_issue_samples` جزئیات نمونه‌ها را نشان می‌دهد. مقدار `database_file_unchanged` باید `true` باشد.

این بسته صرفاً تشخیص است؛ هیچ اصلاح خودکاری انجام نمی‌دهد. پس از مشاهده علت دقیق، اصلاح یکپارچه و همراه با پشتیبان تهیه می‌شود.
