# گزارش ادغام BEHZAD_AI

تاریخ: 2026-12-18T23:30:03+03:30
محیط: staging

## منابع
- پروژه فعلی: /storage/emulated/0/Download/BEHZAD_AI
- نسخه قدیمی: /storage/emulated/0/Download01/BEHZAD_AI
- پشتیبان دیتابیس اصلی: $BACKUP_DIR
  - SHA-256 اصلی: f4bfe20c2bd6071057d2135913a835afd56fa8d96c1e4edf982229cab73739f8

## تغییرات
| مسیر | منبع | اقدام |
|---|---|---|
| docs/legacy/README_FA_v0.3.md | LEGACY/README_FA.md | کپی |
| src/integrations/legacy_webui/server.py | LEGACY/main.py | تطبیق‌یافته با import پویا |
| src/integrations/legacy_webui/static/* | LEGACY/static/* | کپی |
| requirements/legacy_webui.txt | LEGACY/requirements.txt | ایزوله‌شده |
| .env.example | ادغام | کلیدهای API به‌صورت کامنت |

## بدون تغییر
- main.py (entrypoint فعلی حفظ شد)
- requirements.txt فعلی
- database/behzad_ai.sqlite3 (دست‌نخورده)
- frontend/

## اقدامات بعدی
- تأیید صریح مالک برای انتقال از staging به پروژه اصلی
