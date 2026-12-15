# بسته اجرایی ۰۱ — زیرساخت داده و دریافت اطلاعات

## هدف
این بسته به‌صورت افزایشی در ریشه پروژه موجود `BEHZAD_AI` نصب می‌شود. دیتابیس مرکزی SQLite حفظ می‌شود و هیچ دیتابیس موازی ساخته نمی‌شود.

## اصلاح قطعی این نسخه
پاسخ خام ذخیره‌شده TSETMC در این پروژه دارای ساختار `{"marketwatch": [...]}` و کلیدهای واقعی `insCode`، `lva` و `lvc` است. نگاشت قبلی `lva` را نمی‌شناخت و در نتیجه ۴۱۹۶ ردیف دریافتی به نماد تبدیل نمی‌شدند. در این بسته `lva` به‌عنوان نماد و `lvc` به‌عنوان شرح/نام ابزار شناخته می‌شود. شناسه پایدار ابزار از `insCode` گرفته می‌شود؛ `insID` جایگزین آن نمی‌شود.

## نصب در Termux
از ریشه پروژه:

```bash
unzip -o PACKAGE_01_DATA_INFRASTRUCTURE.zip
bash PACKAGE_01/install_termux.sh
```

برای نصب وابستگی‌های استخراج PDF/XLSX/XLS (در صورت نیاز و با اینترنت):

```bash
python -m pip install -r PACKAGE_01/requirements-stage01.txt
```

## آزمون واقعی دریافت داده
پس از نصب، از ریشه پروژه اجرا کنید:

```bash
python -m src.data.cli market-watch
python -m src.data.cli sources
```

سپس شناسه یکی از نمادهای ذخیره‌شده را بردارید و اجرا کنید:

```bash
python -m src.data.cli history INS_CODE --top 0
```

این فرمان instrument_info، quote، daily_history، client_type و shareholders را جداگانه دریافت و نتیجه هر endpoint را در `ingestion_runs` ثبت می‌کند. خطای endpointها پنهان نمی‌شود و وضعیت partial ثبت خواهد شد.

## آزمون Codal و RSS/Atom

```bash
python -m src.data.cli codal-search --params '{"PageNumber":1,"PageSize":10}'
```

پارامترهای جستجوی Codal غیررسمی و وابسته به نسخه سرویس هستند. قبل از استفاده عملیاتی، خروجی و محدودیت آن بررسی شود.

فایل `config/stage01_rss_feeds.json` عمداً خالی می‌ماند. فقط فیدهایی را اضافه کنید که ناشر و URL آن‌ها را خودتان تأیید کرده‌اید. پس از ثبت فید:

```bash
python -m src.data.cli rss economic_news https://YOUR-VERIFIED-FEED
```

برای آزمون read-only اتصال Codal و RSSهای ثبت‌شده:

```bash
python scripts/stage01_live_source_diagnostic_v2.py
```

## حفاظت دیتابیس
نصب‌کننده پیش از هر تغییر از SQLite موجود با SQLite Backup API نسخه پشتیبان می‌گیرد. سپس Migrationهای مرکزی را با کنترل checksum اجرا می‌کند. فایل دیتابیس داخل ZIP نیست و روی دیتابیس موجود overwrite نمی‌شود.

## محدودیت‌های صریح
- TSETMC CDN و Codal Search در کد فعلی endpointهای غیررسمی/مستندنشده‌اند؛ پایداری، SLA و سازگاری آینده تضمین‌شده نیست.
- اجرای تست fixture واقعی، صحت parser را ثابت می‌کند؛ اتصال زنده در Termux را ثابت نمی‌کند.
- PDF متنی با `pypdf`، XLSX با `openpyxl` و XLS با `xlrd` استخراج می‌شود. PDF اسکن‌شده نیازمند OCR است و خودکار به‌عنوان استخراج موفق ثبت نمی‌شود.
- استخراج فایل، به معنی استخراج کامل و بدون خطای تمام صورت‌های مالی نیست؛ نتیجه هر سند باید با وضعیت و شواهد خود بررسی شود.
- نگاشت canonical فقط برای نگاشت‌های دقیق، دارای شواهد و تأییدشده اعمال می‌شود. برچسب‌های candidate/unmapped خودکار به مفهوم مالی تبدیل نمی‌شوند.
- افزایش سرمایه و سود تقسیمی در سطح عنوان اطلاعیه قابل طبقه‌بندی است؛ استخراج قطعی مبلغ افزایش سرمایه و DPS نیازمند سند واقعی، داده قابل خواندن و آزمون پذیرش موردی است.
- واحد، ارز، تعدیل قیمت و timezone در صورت نبود شواهد صریح حدس زده نمی‌شوند و NULL/unknown باقی می‌مانند.
- RSS بدون URL تأییدشده توسط اپراتور فعال نمی‌شود.

## معیار اعلام تکمیل
این ZIP به‌تنهایی مرحله ۰۱ را Completed نمی‌کند. پس از نصب باید آزمون زنده TSETMC، Codal و حداقل یک RSS/Atom تأییدشده اجرا شود؛ دریافت نمادها و quote/history/client_type/shareholders باید در دیتابیس مرکزی ثبت شود؛ وضعیت PDF/XLSX/XLS و canonical mapping باید با اسناد واقعی اثبات شود. تا آن زمان وضعیت مرحله `In_progress` یا `Awaiting_source` است.
