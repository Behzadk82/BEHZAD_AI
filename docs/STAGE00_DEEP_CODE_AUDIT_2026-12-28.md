# ممیزی عمیق مرحله صفر — BEHZAD_AI
تاریخ ممیزی: 2026-12-28
شاخه مبنا: `agent/master-spec-alignment-20261228`
HEAD هنگام ممیزی: `3cc2bf09ad607874bcd15003f7a860afab9c84b4`
مرجع کد: مخزن GitHub؛ SQLite عملیاتی و فایل محلی Termux در این ممیزی باز نشده‌اند.

## 1) دامنه و روش

درخت recursive شاخه مبنا به‌طور کامل دریافت شد: 1,968 ورودی، شامل 1,599 فایل و 369 پوشه؛ پاسخ GitHub مقدار `truncated=false` داشت. این عدد فقط فایل‌های track‌شده در Git است و شامل محتوای SQLite یا فایل‌های محلی گوشی نیست.

شمارش فایل‌ها:
- Python: 617
- bytecode ثبت‌شده: 289 فایل `.pyc`
- Markdown: 227
- JSON: 149
- SQL: 66
- ZIP: 7

فایل‌های کلیدی Stage 01 و Stage 02 به‌صورت مستقیم از GitHub خوانده شدند. این گزارش فقط یافته‌های اثبات‌شده در فایل‌های خوانده‌شده را ثبت می‌کند؛ بررسی سطر‌به‌سطر تمام 617 فایل Python هنوز ادامه دارد و در این مرحله ادعای اتمام آن نمی‌شود.

## 2) موجودی و انحراف ساختاری

### 2.1 ریشه مخزن
در ریشه، علاوه بر اجزای استاندارد پروژه، موارد زیر وجود دارد:
- installerهای متعدد `INSTALL_PACKAGE_*.py` و `INSTALL_PHASE*.py`
- ZIPهای بسته و نسخه‌های استخراج‌شده PACKAGE_*
- فایل‌های diagnostic و baseline مربوط به تاریخ‌های مختلف
- چند فایل تنظیمات/requirements و اسکریپت‌های اجرایی منفرد
- مسیرهای `config/` و فایل ریشه‌ای `config.py` در کنار تنظیمات مرکزی

نتیجه: مرز بین source اصلی، installer، snapshot، evidence و payloadهای قدیمی روشن نیست. هیچ موردی در این ممیزی حذف یا جابه‌جا نشده است.

### 2.2 پوشه src
مسیرهای اصلی موجود شامل:
`core`, `data`, `indicators`, `technical_analysis`, `fundamentals`, `valuation`, `macro`, `quantitative`, `ai_ecosystem`, `market_sentiment`, `market_intelligence`, `risk`, `portfolio`, `derivatives`, `behavioral_finance`, `paper_trading`, `strategy`, `reporting`, `observability`, `security`, `analyst_knowledge`.

انحراف‌های قطعی:
- هر دو مسیر `src/backtest/` و `src/backtesting/` موجودند؛ مالکیت کد و مصرف‌کننده‌های هر دو باید پیش از ادغام مشخص شود.
- `src/api/` در درخت فعلی وجود ندارد، درحالی‌که سند مادر آن را در معماری هدف قرار داده است. وجود `server/` یا dashboard به‌تنهایی جای قرارداد API پایدار را اثبات نمی‌کند.
- `src/indicators/` چندین ماژول batch و خانواده‌ای دارد؛ رجیستری مرکزی همه آن‌ها را import می‌کند، بنابراین حذف/ادغام بدون بررسی import و تست ممنوع است.
- نسخه‌های متعدد PACKAGE_08 و PACKAGE_12/13 هم‌زمان در مخزن نگهداری شده‌اند؛ نسخه مرجع هرکدام باید با hash، manifest و مصرف‌کننده‌ها تعیین شود.

### 2.3 آلودگی Git
289 فایل `.pyc` در Git track شده‌اند، با وجود اینکه ignore rule فعلی این نوع فایل را نادیده می‌گیرد. اضافه‌کردن ignore به‌تنهایی فایل‌های از قبل track‌شده را خارج نمی‌کند. پاکسازی باید در یک تغییر جداگانه با فهرست دقیق فایل‌ها، بدون حذف شواهد تاریخی و بدون دست‌زدن به داده عملیاتی انجام شود.

## 3) بررسی مستقیم فایل‌های هسته و Stage 01

| فایل | اندازه خوانده‌شده | یافته |
|---|---:|---|
| `src/core/config.py` | 39 خط | مسیر پیش‌فرض DB برابر `database/behzad_ai.sqlite3` است؛ env override دارد. این مسیر پیش‌فرض، مسیر عملیاتی گوشی را اثبات نمی‌کند. |
| `src/core/database.py` | 180 خط | Gateway مرکزی وجود دارد؛ read-only URI و query_only پیاده شده‌اند. متد `connect()` پوشه والد را می‌سازد، پس هر بررسی عملیاتی باید صریحاً از مسیر read-only استفاده کند. |
| `src/data/http.py` | 51 خط | HTTP JSON client با timeout، retry، rate interval و سقف اندازه پاسخ وجود دارد؛ محدودیت host در سطح این کلاس عمومی تعریف نشده و باید در adapter/provider کنترل شود. |
| `src/data/providers.py` | 318 خط | TSETMC و Codal adapters وجود دارند؛ خود docstring، endpointهای TSETMC/Codal را غیرمستند/غیررسمی معرفی می‌کند. |
| `src/data/contracts.py` | 200 خط | قراردادهای ورودی وجود دارند؛ boolean و non-finite numeric رد می‌شوند و تاریخ مبهم به‌عنوان warning گزارش می‌شود. |
| `src/data/service.py` | 2,851 خط | سرویس ingestion/persistence/quality و پردازش Codal بسیار بزرگ و چندمسئولیتی است؛ نیازمند نقشه تابع‌به‌تابع، وابستگی‌ها و مرزبندی تراکنش‌هاست. |
| `src/core/market_data_contracts.py` | 345 خط | سرویس قرارداد و persistence داده بازار از Gateway مرکزی استفاده می‌کند؛ مسیر ساخت schema را در constructor انجام نمی‌دهد. |
| `src/core/market_data_service.py` | 173 خط | سرویس دیگری با مسئولیت مشابه ingestion/persistence بازار وجود دارد. هم‌پوشانی با `MarketDataContractService` و `DataService` باید دقیقاً با call graph تعیین تکلیف شود. |
| `scripts/termux_bridge/stage01_db_readonly_audit.py` | درخت تأیید شد | ابزار بازرسی read-only در مخزن موجود است؛ اجرای آن روی گوشی در این نشست انجام نشده است. |

### نتیجه Stage 01 در این نقطه
کدهای دریافت داده، adapter، قرارداد، هویت ابزار، persistence، کیفیت و Codal در مخزن وجود دارند؛ اما «وجود فایل» مساوی پذیرش عملیاتی نیست. موارد زیر همچنان باید جداگانه اثبات شوند:
1. منبع واقعی و دسترس‌پذیری پایدار TSETMC/Codal؛
2. نگاشت معنای فیلدها، واحد و ارز؛
3. جداسازی `published_at`, `observed_at`, `received_at`, `processed_at`؛
4. پوشش واقعی نمادها و هویت پایدار؛
5. replay/checkpoint و رفتار retry در قطع شبکه؛
6. اجرای read-only روی SQLite واقعی گوشی و hash قبل/بعد؛
7. اجرای کامل آزمون‌های Stage 01 در Termux.

## 4) اندیکاتورها — آنچه در کد هست در برابر آنچه مرجع می‌خواهد

### 4.1 موجودی کد
در `src/indicators/` حدود 30 فایل Python منبعی دیده شد، از جمله:
`engine.py`, `advanced.py`, `trend.py`, `momentum.py`, `volatility.py`, `volume.py`, `statistical.py`, `cycles.py`, `composite.py`, `price_structure.py`, `orderflow.py`, `iran_market.py`, `registry.py`, `mother_catalog.py`, `mother_engine.py`, `mother_execution.py`, `advanced_service.py` و CLIها.

گزارش موجود `reports/stage01_02_audit.json` مقدار `CATALOG count=204` را برای رجیستری ثبت کرده است. کاتالوگ مرجع مادر در `mother_catalog.py` ده گروه 2.1 تا 2.10 و مجموع 222 ردیف مرجع دارد. این دو عدد هم‌معنی نیستند: 204 مورد در رجیستری اجراشدنی/ثبت‌شده و 222 مورد در فهرست مرجع. پوشش دقیق هر ردیف باید با نگاشت تک‌به‌تک و اجرای واقعی تابع تعیین شود؛ صرف ساخت کاتالوگ 222 ردیفی اثبات پیاده‌سازی نیست.

### 4.2 دسته‌های مرجع
- 2.1 روند: SMA, EMA, WMA, VWMA, SMMA, DEMA, TEMA, HMA, ZLEMA, KAMA, ALMA, Supertrend, Ichimoku, Parabolic SAR, ADX, Aroon, Vortex, DMI و سایر موارد.
- 2.2 مومنتوم: RSI, Stochastic RSI/Oscillator, Williams %R, CCI, ROC, Momentum, MACD Histogram, TSI, Ultimate Oscillator, Fisher, RVI, CMO و سایر موارد.
- 2.3 نوسان: Bollinger, ATR/NATR, Keltner, Donchian, Historical/Parkinson/Garman-Klass/Rogers-Satchell/Yang-Zhang volatility, Ulcer, Choppiness و سایر موارد.
- 2.4 حجم: OBV, MFI, CMF, ADL, VWAP/Anchored VWAP, Volume Profile, PVT, Force Index, Klinger, NVI/PVI, Relative Volume, Volume Delta و سایر موارد.
- 2.5 ساختار قیمت: Pivotها، Fibonacci، ZigZag، Fractals، Breakout، Support/Resistance، Trendlines، Gann، Andrews Pitchfork و سایر موارد.
- 2.6 جریان سفارش/نقدشوندگی: Footprint، Delta/Cumulative Delta، Bid/Ask Imbalance، DOM، Time & Sales، Heatmap، Open Interest، Absorption و سایر موارد.
- 2.7 آماری/ریاضی: Z-score، Regression، R²، Correlation، Covariance، Beta/Alpha، Sharpe/Sortino، Drawdown، Hurst، Entropy، Skew/Kurtosis، Monte Carlo و سایر موارد.
- 2.8 چرخه/زمان: Ehlers MESA، Hilbert، Dominant Cycle، Fourier/Wavelet، Seasonality و سایر موارد.
- 2.9 ترکیبی/پیشرفته: TTM Squeeze، QQE، WaveTrend، VFI، Chandelier Exit، ATR Trailing Stop، Range Filter و سایر موارد.
- 2.10 ایران: قدرت خرید حقیقی/حقوقی، سرانه خرید/فروش، ورود/خروج پول حقیقی، ارزش خرد، حجم مشکوک، صف‌ها، تغییر مالکیت، شناوری، بازده تعدیل‌شده سود نقدی و همبستگی شاخص.

### 4.3 مرزهای مهم پیاده‌سازی
- `orderflow.py` ورودی معامله و order-book snapshot می‌خواهد؛ بدون فید معتبر واقعی نمی‌توان خروجی آن را به‌عنوان تحلیل بازار واقعی پذیرفت.
- `iran_market.py` محاسبات pure دارد؛ خودش منبع زنده نمی‌خواند.
- `advanced.py` و `composite.py` باید از نظر همسانی قرارداد ورودی، warm-up، null و تعریف فرمول جداگانه بررسی شوند.
- مستندات Stage 02 صریحاً می‌گویند engine داده را fetch/resample/adjust/align نمی‌کند.
- آزمون خانواده‌ها باید برای تمام توابع public و هر فرمول، fixture عددی مرجع، ورودی نامعتبر، null، warm-up و لبه‌های عددی داشته باشد.

## 5) تحلیل‌های برنامه‌ریزی‌شده و وضعیت کد

کاتالوگ‌های موجود نشان می‌دهند دامنه هدف فقط اندیکاتور نیست:
- تکنیکال/رفتار قیمت: trend horizons، swing pivots، HH/HL/LH/LL، BOS/CHoCH، multi-timeframe، candle geometry، chart patterns، breakout/false breakout، pullback، Fibonacci/Gann/Pitchfork، Elliott/Harmonic، supply-demand/FVG/liquidity pools، VPA/divergence/cycles.
- بنیادی: استخراج صورت مالی، mapping مفاهیم، دوره‌ها، نسبت‌ها و provenance.
- ارزش‌گذاری: DCF، نسبی، NAV/SOTP و حساسیت مفروضات.
- کلان و کمی: متغیرهای اقتصاد کلان، رگرسیون/همبستگی/ریسک و ثبت اجرای مدل.
- AI/ML: dataset/feature registry، split زمانی، baseline، leakage controls، مدل و آزمایش نسخه‌دار، calibration، drift، explainability، abstain و rollback.
- احساسات، صنعت، رویدادمحور، ریزساختار، ریسک عمومی، پرتفوی مجازی، مشتقات، مالی رفتاری، بک‌تست و گزارش‌دهی.
وجود catalog یا package به‌تنهایی اتصال end-to-end و پذیرش داده واقعی را اثبات نمی‌کند.

## 6) شواهد و خطاهای قبلی قابل اتکا

- `reports/stage01_02_audit.json` یک گزارش قدیمی است: 39 PASS و 4 FAIL. از جمله migration 0009 در دیتابیس آن گزارش اعمال نشده بود و تعداد migrationها 8 در برابر 9 گزارش شده بود. چون این گزارش مربوط به اجرای قبلی است، وضعیت فعلی SQLite را نشان نمی‌دهد.
- همان گزارش SQL migration را با parser پایتون بررسی کرده و خطای SyntaxError ثبت کرده است؛ این کنترل، آزمون معتبر SQL نیست و باید با SQLite migration test جایگزین/تکمیل شود.
- PR #63 دارای دروازه پذیرش Stage 01/02 و آزمون‌های تکمیلی است؛ PR باز است و مستقل از PR #64 می‌باشد. CI برای commit ثبت‌شده PR #63 موفق گزارش شده، اما این به معنای پذیرش Termux یا منبع واقعی نیست.
- CI روی PR #64 در SHA قبلی شکست خورد: 818 passed، 5 skipped، 17 subtests passed و یک تست fail. علت دقیق، ترتیب بررسی directory ZIP entry در `package_builder.py` بود؛ اصلاح در commit `3cc2bf09ad607874bcd15003f7a860afab9c84b4` ثبت شد. اجرای CI برای این SHA جدید در حال انجام است؛ هنوز PASS اعلام نمی‌شود.

## 7) وضعیت وظایف 240گانه

فایل‌های crosswalk 240 ردیفی در مخزن وجود دارند، اما `PROJECT_CONTROL/MASTER_TASK_LIST.md` در وضعیت فعلی، متن canonical نام‌گذاری‌شده 240 وظیفه را به‌صورت یک فهرست کامل و قابل‌تطبیق ارائه نمی‌کند. فایل candidate و فایل‌های تکمیلی نیز موجودند. تا تطبیق منبع canonical از تاریخچه/منبع مادر:
- هیچ نام، شماره یا ترتیب وظیفه تغییر نمی‌کند؛
- crosswalk جایگزین فهرست مادر تلقی نمی‌شود؛
- هیچ شناسه جدیدی به‌عنوان وظیفه اصلی 1–240 ثبت نمی‌شود.

## 8) محدودیت ورودی ALL_SOURCE

جست‌وجوی فایل‌های قابل‌دسترسی این نشست، فایل مستقلی با نام `ALL_SOURCE.txt` را برنگرداند؛ فایل کتابخانه‌ای مرتبط با نام «اسناد 19.txt» سند/نقشه پروژه است، نه dump کامل source. بنابراین ممیزی فعلی بر مبنای GitHub tree و فایل‌های GitHub خوانده‌شده است. هر بخش از کد محلی گوشی که هنوز به GitHub منتقل نشده باشد، در این گزارش پوشش داده نشده است.

## 9) گام اجرایی بعدی — Stage 01

مرحله 01 فقط پس از تکمیل baseline مرحله صفر، با ترتیب زیر اجرا می‌شود:
1. تطبیق همه قابلیت‌های Stage 01 با فایل اجرایی، تابع/کلاس، test، migration و منبع؛ بدون تغییر DB.
2. خواندن کامل `src/data/service.py` به بخش‌های تابعی و ترسیم call graph؛ تعیین هم‌پوشانی با `MarketDataService` و `MarketDataContractService`.
3. بررسی کامل contracts، provider، HTTP، instrument identity، Codal extractor/attachments و market data service.
4. بررسی هر migration مرتبط با Stage 01 روی دیتابیس آزمایشی، نه SQLite عملیاتی.
5. اجرای تست‌های Stage 01 در CI و ساخت گزارش capability-by-capability.
6. اجرای فقط‌خواندنی روی Termux و ثبت hash قبل/بعد؛ تا دریافت خروجی واقعی، این دروازه NOT_RUN باقی می‌ماند.
7. رفع نقص‌ها در همان ماژول موجود؛ بدون ساخت ماژول هم‌نقش یا جابه‌جایی فایل‌ها.

**وضعیت مرحله صفر: IN_PROGRESS — ممیزی کامل سطر‌به‌سطر 617 فایل Python هنوز انجام نشده است.**
**وضعیت مرحله 01: NOT_ACCEPTED — وجود کد و تست به‌تنهایی تکمیل مرحله را ثابت نمی‌کند.**


## 10) یافته اجرایی جدید از ممیزی تابعی Stage 01

### 10.1 اشکال اثبات‌شده
تابع `DataService.database_quality_snapshot()` در نسخه اولیه با وجود docstring و خروجی `read_only=True`، از `Database.connect()` استفاده می‌کرد؛ این اتصال SQLite را در حالت read-write باز می‌کند. در انتها نیز `health_check()` از همان مسیر writable استفاده می‌کرد. آزمون قبلی فقط تعداد ردیف‌های `data_quality_issues` را قبل و بعد مقایسه می‌کرد؛ بنابراین عدم تغییر آن جدول، read-only بودن واقعی اتصال را اثبات نمی‌کرد.

### 10.2 اصلاح ثبت‌شده
- `Database.read_only_health_check()` اکنون از اتصال `mode=ro` و `PRAGMA query_only=ON` استفاده می‌کند و `PRAGMA quick_check` را در همان اتصال read-only اجرا می‌کند.
- `DataService.database_quality_snapshot()` اکنون از `connect_readonly()` و `read_only_health_check()` استفاده می‌کند.
- آزمون `test_database_quality_snapshot_is_read_only_and_reports_real_coverage` تقویت شد: استفاده از `Database.connect()` در snapshot با patch ممنوع می‌شود و SHA-256 فایل DB قبل و بعد باید یکسان باشد.

### 10.3 وضعیت شواهد
- کد و آزمون در شاخه ممیزی ثبت شده‌اند.
- اجرای CI برای آخرین HEAD پس از این اصلاحات هنوز باید نتیجه دهد.
- این آزمون، حفاظت اتصال در محیط CI را می‌سنجد؛ جایگزین بازرسی read-only روی SQLite واقعی Termux نیست.


## 11) بررسی تابع‌به‌تابع DataService و اصلاح درگاه دیتابیس

### 11.1 نقشه مسئولیت‌های `src/data/service.py`
- خطوط 349–384: ساخت سرویس، migration initialization، ثبت providerها و ثبت ingestion run.
- خطوط 385–575: upsert هویت ابزار، نگهداری market-watch خام و ذخیره quote/market-watch استانداردشده.
- خطوط 576–800: نگهداری تاریخچه روزانه، کنترل تاریخ منبع، OHLCV، dedup و issueهای کیفیت.
- خطوط 801–937: خواندن تاریخچه، دریافت market-watch و جستجوی نماد.
- خطوط 938–1030: نرمال‌سازی client-type و ذخیره participant/shareholder payload.
- خطوط 1031–1170: دریافت quote/history/client-type/shareholder برای یک ابزار و ثبت outcome مستقل هر feed.
- خطوط 1171–1432: حل هویت Codal با شناسه‌های دقیق، ذخیره سند، backfill هویت و ذخیره رویداد شرکتی.
- خطوط 1433–1620: جستجوی Codal، دریافت جزئیات سند، استخراج صورت مالی و RSS.
- خطوط 1621–1771: گزارش کیفیت عملیاتی؛ این متد داده کیفیت را به‌روزرسانی می‌کند و read-only نیست.
- خطوط 1772–2041: snapshot پوشش دیتابیس؛ پس از اصلاح جدید، اتصال read-only واقعی دارد.
- خطوط 2042–2081: audit قرارداد مشاهده؛ این متد عمداً رکورد audit درج می‌کند.
- خطوط 2082–2178: واکشی و استخراج جزئیات Codal و پیوست‌ها.
- خطوط 2179–2851: استخراج ساختار HTML، جدول، طبقه‌بندی صورت مالی، واحد/دوره/تاریخ صریح و line itemهای خام.

### 11.2 نقاطی که هنوز نیازمند اصلاح/تصمیم‌اند
1. `collect_symbol_history` برای history هم در `market_history_records` و هم در `market_observations` رکورد ذخیره می‌کند؛ لازم است روشن شود این دو نسخه برای چه مصرف‌کننده‌های مستقلی لازم‌اند و سیاست retention/dedup آن‌ها چیست.
2. quote نیز در مسیر `market_data_records` و سپس در حلقه عمومی `market_observations` ذخیره می‌شود؛ دوگانگی باید با query consumerها و schema بررسی شود.
3. `_persist_participant_observation` exceptionهای ردیف را می‌گیرد اما جزئیات خطا را فقط به شمارنده rejected تبدیل می‌کند؛ علت رد برای diagnostics کافی ثبت نمی‌شود.
4. `database_quality_snapshot` اکنون read-only است، اما `quality_report` عمداً issueها را درج/resolve می‌کند؛ نام و مستندات این دو رفتار باید واضح بمانند تا ابزارهای audit اشتباهاً مسیر write را صدا نزنند.
5. فایل `src/data/service.py` 2,851 خط و چند حوزه (TSETMC، Codal، RSS، کیفیت، persistence و استخراج) را در یک کلاس/فایل گرد آورده است. قبل از هر refactor باید call graph و مصرف‌کننده‌های public API ثبت شوند؛ فعلاً جابه‌جایی ممنوع است.

### 11.3 دور زدن Database Gateway در استخراج Codal
در `src/core/codal_financial_extractor.py`، تابع `persist_extraction` مستقیماً `sqlite3.connect(db_path)` را فراخوانی می‌کرد؛ این مسیر برخلاف قانون یک Database Gateway بود. اصلاح شد تا از `Database(db_path).connect()` استفاده کند. آزمون جدید `test_financial_extractor_uses_central_database_gateway` فراخوانی Gateway مرکزی را با spy ثبت و بررسی می‌کند.

### 11.4 وضعیت پذیرش پس از این اصلاح
این اصلاحات روی branch ممیزی ثبت شده‌اند؛ نتیجه CI روی آخرین HEAD هنوز در انتظار است. هیچ migration یا SQLite عملیاتی اجرا/تغییر داده نشده است.


## 12) ثبت دروازه پذیرش قابلیت‌های Stage 01

از شاخه کاری قبلی Stage 01، فقط اجزای مربوط به مرحله 01 (نه تغییرات مرحله 02) به شاخه ممیزی منتقل شدند:
- 20 شناسه مستقل `STAGE01-*` به `PROJECT_CONTROL/CAPABILITY_REGISTRY.json` اضافه شد؛ 128 رکورد قبلی حفظ شد و مجموع به 148 رسید.
- ابزار `tools/stage_acceptance.py` و آزمون‌های آن اضافه شدند.
- آزمون مستقیم `tests/test_data_contracts.py` اضافه شد.
- CI اکنون پس از full pytest، دستور `python tools/stage_acceptance.py --stage 01 --no-db` را اجرا می‌کند تا شاهد آزمون واحد به تفکیک قابلیت ثبت شود.
- تطبیق ماشینی رجیستری با درخت GitHub انجام شد: 20 قابلیت، 44 ارجاع فایل و **هیچ فایل اعلام‌شده مفقود نیست**.

این نتیجه فقط وجود فایل‌ها و قابلیت اجرای تست‌های اعلام‌شده را هدف می‌گیرد؛ هنوز به معنی پذیرش نهایی Stage 01 نیست. CI روی HEAD جدید و سپس اجرای Termux و منبع واقعی همچنان لازم‌اند.


## 13) Instrument Identity — constructor side-effect correction

در `src/core/instrument_identity.py`، سازنده `InstrumentIdentityService` تابع `_initialize()` را اجرا می‌کرد. این تابع فقط برای بررسی وجود جدول‌ها بود، اما از `Database.connect()` استفاده می‌کرد؛ این اتصال در صورت نبود فایل می‌تواند DB خالی و پوشه والد بسازد. این رفتار با قانون عدم ساخت دیتابیس ضمنی ناسازگار بود.

اصلاح شد:
- ابتدا وجود فایل مرکزی بررسی می‌شود؛ در صورت نبود فایل، `IdentityError` برمی‌گردد و هیچ پوشه/DB ساخته نمی‌شود.
- بررسی جدول‌ها با `connect_readonly()` انجام می‌شود.
- آزمون `test_constructor_does_not_create_missing_database` نبود فایل و پوشه جدید را assert می‌کند.

CI این اصلاح جدید هنوز منتظر نتیجه اجرای شاخه است.


## 14) ممیزی رجیستری یکپارچه اندیکاتورها — اصلاح نتیجه قبلی

**اصلاح مهم:** نتیجه ثبت‌شده در نسخه قبلی این گزارش درباره خارج‌بودن هشت ماژول از رجیستری مرکزی نادرست بود. بررسی کامل انتهای `src/indicators/advanced.py` نشان داد این ماژول‌ها در آن فایل import و merge می‌شوند؛ `registry.py` نیز `advanced` را وارد می‌کند. بنابراین وجود آن‌ها در مسیر رجیستری مرکزی برقرار است و نباید آن‌ها را قابلیت‌های جداافتاده معرفی کرد.

### 14.1 فایل‌های منبع بررسی‌شده
در شاخه `agent/master-spec-alignment-20261228`، محتوای کامل 19 فایل زیر دریافت و فهرست تعریف‌ها و کلیدهای `INDICATORS` استخراج شد:
- `engine.py` (12 کلید)
- `advanced.py` (20)
- `trend.py` (23)
- `momentum.py` (22)
- `volatility.py` (15)
- `volume.py` (19)
- `price_structure.py` (20)
- `orderflow.py` (20)
- `statistical.py` (22)
- `cycles.py` (11)
- `composite.py` (20)
- `iran_market.py` (4)
- `stage02_batch1.py` (5)
- `stage02_iran_batch1.py` (5)
- `stage02_iran_batch2.py` (5)
- `stage02_iran_batch3.py` (5)
- `stage02_iran_batch4.py` (5)
- `stage02_iran_batch5.py` (5)
- `stage02_iran_batch5_code105.py` (5)

### 14.2 شمارش استاتیک کلیدها
- تعداد کل تعریف‌های کلید در فایل‌ها: **243**
- تعداد شناسه‌های یکتای کلید: **229**
- تعداد گروه‌های دارای نام تکراری: **13**
- تعداد تعریف‌های تکراری مازاد: **14**
- این شمارش از کلیدهای دیکشنری منبع استخراج شده است؛ هنوز به‌تنهایی اثبات نمی‌کند تمام فرمول‌ها از نظر ریاضی، warm-up، missing-data، timezone، ورودی‌ها و کاربرد بازار صحیح‌اند.

### 14.3 مسیر ادغام واقعی
- `registry.py`، `engine` و `advanced` را وارد می‌کند.
- `advanced.py` خانواده‌های trend، momentum، volatility، volume، price_structure، orderflow، statistical، cycles، composite و iran_market را وارد و merge می‌کند.
- `registry.py` علاوه بر آن `stage02_batch1` و بسته‌های `stage02_iran_batch1` تا `stage02_iran_batch5_code105` را merge می‌کند.
- در پایان، `MISSING_FUNCTIONS` و `EXTRA_FUNCTIONS` کنترل می‌شوند و اختلاف نام کلیدهای `INDICATORS` و `FUNCTIONS` باعث RuntimeError می‌شود.
- همین کنترل نام‌ها، صحت فرمول، نبود shadowing، هم‌معنایی پیاده‌سازی‌های تکراری یا اتصال API را اثبات نمی‌کند.

### 14.4 برخورد نام‌های تکراری
گروه‌های دارای تعریف تکراری عبارت‌اند از:
`STOCHASTIC`, `PRICE_LIMIT_POSITION`, `ORDER_BOOK_IMBALANCE`, `RETAIL_FLOW_IMBALANCE`, `ADVANCE_DECLINE_LINE`, `VORTEX`, `LINEAR_REGRESSION_INDICATOR`, `RVI`, `CMO`, `IRAN_FREE_FLOAT_CHANGE`, `IRAN_VOLUME_TO_FREE_FLOAT_RATIO`, `IRAN_DIVIDEND_ADJUSTED_RETURN`, `IRAN_EQUAL_WEIGHT_INDEX_RETURN`.

چون ادغام با `dict.update()` انجام می‌شود، تعریف واردشده در مرحله بعدی، تعریف قبلی با همان نام را جایگزین می‌کند. این رفتار فعلاً به‌عنوان ریسک shadowing ثبت می‌شود. قبل از تغییر باید ورودی/خروجی و بدنه هر دو نسخه، آزمون‌ها و مصرف‌کننده‌ها مقایسه شوند؛ حذف یا ادغام هیچ تعریف بدون این بررسی مجاز نیست.

### 14.5 وضعیت واقعی قابلیت اندیکاتورها
- **کد منبع موجود:** 229 شناسه یکتا در دیکشنری‌های ماژول‌ها.
- **ادغام استاتیک در رجیستری:** مسیر import/merge برای خانواده‌های بالا مشاهده شد.
- **قابل‌فراخوانی از Engine/API/UI:** هنوز برای تمام 229 مورد به‌صورت انتها‌به‌انتها اثبات نشده است.
- **صحت محاسبات:** هنوز ممیزی ریاضی سطر‌به‌سطر همه بدنه‌ها و مقایسه با مراجع مستقل کامل نشده است.
- **داده موردنیاز:** orderflow، depth، footprint، liquidation و موارد مشابه تا زمانی که feed واقعی و معتبر پذیرفته نشود، از نظر داده عملیاتی `AWAITING_SOURCE` هستند.
- **آزمون پوشش:** هنوز ماتریس یک‌به‌یک 229 شناسه ↔ تابع ↔ تست مرجع ↔ endpoint/مصرف‌کننده ↔ داده لازم تکمیل نشده است.

بنابراین 229 عدد، موجودی استاتیک تعریف‌هاست؛ نه تعداد اندیکاتورهای پذیرفته‌شده یا آماده تولید. این بخش همچنان در Stage 00 باز است و پیش از پذیرش Stage 02 باید ممیزی فرمول‌ها و مسیرهای فراخوانی تکمیل شود.


## 15) هویت نماد — جلوگیری از شناسه ساختگی

بررسی قرارداد ورودی نشان داد `validate_instrument_identity()` همه aliasهایی را که provider و `DataService` می‌پذیرند پوشش نمی‌داد و مقدار boolean می‌توانست به رشته `"True"` تبدیل و به‌عنوان شناسه پذیرفته شود. همین تبدیل در مرز persistence نیز وجود داشت.

اصلاحات:
- aliasهای `instrumentID`, `instrument_id`, `insId`, `lva`, `lVa`, `LVA`, `shortname`, `instrumentName` به قرارداد اضافه شدند.
- boolean در شناسه یا نماد در مرز قرارداد رد می‌شود.
- `DataService._upsert_instrument()` پیش از نوشتن، boolean identity را رد می‌کند.
- دو آزمون قرارداد و یک آزمون persistence اضافه شدند تا رکوردی با شناسه boolean در جدول instruments ساخته نشود.

این تغییر فقط ورودی نامعتبر را رد می‌کند؛ هویت یا alias جدیدی حدس نمی‌زند.


## 16) Codal XLSX attachment extraction — archive safety

بررسی `src/data/codal_attachments.py` نشان داد فایل XLSX فقط با signature و وجود `xl/workbook.xml` بررسی می‌شد؛ پیش از `zf.read()` هیچ محدودیت تعداد عضو، اندازه بازشده یا نسبت فشرده‌سازی وجود نداشت. محدودیت دانلود 20MB به‌تنهایی مانع ZIP bomb نیست.

اصلاح شد:
- حداکثر 2,000 عضو؛
- حداکثر 64MB برای هر عضو و 128MB مجموع داده بازشده؛
- حداکثر نسبت فشرده‌سازی 1000؛
- رد مسیر absolute/traversal، backslash/NUL، collision حروف بزرگ/کوچک، symlink و عضو رمزگذاری‌شده؛
- اعتبارسنجی عدد صحیح مثبت برای `max_sheets` و `max_rows`.

سه regression test برای traversal، compression ratio و extraction limit اضافه شد. نتیجه CI این HEAD هنوز در انتظار است.


## 17) مسیرهای اجرا و سرویس اندیکاتورها — بررسی اتصال به مصرف‌کننده

### 17.1 facadeها و تفاوت دامنه
- `src/indicators/__init__.py` (17 خط): `IndicatorEngine.calculate()` فقط `engine.INDICATORS` را می‌بیند؛ بنابراین facade عمومی ساده، کل 229 شناسه رجیستری یکپارچه را ارائه نمی‌کند و عملاً دامنه پایه را پوشش می‌دهد.
- `src/indicators/service.py` (18 خط): `IndicatorService` facade سازگاری روی `AdvancedIndicatorService` است؛ متد `catalog()` فقط ردیف‌های دیتابیس `indicator_definitions` را می‌خواند، پس قبل از `initialize/register_catalog` ممکن است کاتالوگ خالی یا قدیمی باشد.
- `src/indicators/advanced_service.py` (247 خط): محاسبه را از `registry.FUNCTIONS` dispatch می‌کند، خروجی را به سری‌های عددی finite/null نرمال می‌کند و در صورت `persist=True`، وجود instrument را کنترل و خروجی را در `indicator_value_outputs` ذخیره می‌کند؛ برای single-output سازگاری با `indicator_values` را نیز حفظ می‌کند.
- `advanced_cli.py` و `cli.py` هر دو مسیر init/catalog/calculate دارند؛ CLI پیشرفته از رجیستری یکپارچه استفاده می‌کند، ولی facade ساده `IndicatorEngine` فقط engine پایه را dispatch می‌کند. این تفاوت باید در مستندات API و انتخاب نقطه ورود روشن شود.

### 17.2 adapter داده بازار
`src/indicators/market_data_adapter.py` (88 خط) یک snapshot read-only می‌سازد و برای canonical OHLCV، منبع/شناسه/price basis/timeframe/observed_at و input hash را نگه می‌دارد. اما خروجی آن فقط 19 سری ثابت را محاسبه می‌کند (SMA/EMA/RSI/MACD/ATR/Bollinger/OBV/ADL/Stochastic/ROC/Support-Resistance)، نه تمام 229 شناسه رجیستری. بنابراین «اندیکاتور در registry وجود دارد» با «در snapshot بازار جاری نمایش داده می‌شود» برابر نیست. داده order book و microstructure نیز از OHLCV حدس زده نمی‌شود؛ این محدودیت در خروجی ذکر شده است.

### 17.3 مسیر محاسبه مستقل با پشتیبانی محدود
`src/indicators/market_calculation.py` (320 خط):
- `calculate_indicator()` فقط SMA، EMA، RSI، ATR، MACD، Bollinger و OBV را dispatch می‌کند.
- `load_instrument_ohlcv()` در خط 239 مستقیماً `sqlite3.connect(database_path)` را صدا می‌زند؛ این مسیر از Database Gateway عبور نمی‌کند و اتصال read-only هم صریح نیست.
- loader فقط `market_observations` با `observation_type='daily_history'` را می‌خواند؛ فقط payloadهایی که open/high/low/close/volume کامل دارند نگه می‌دارد و بقیه را بی‌گزارش رد می‌کند. علت/تعداد حذف‌ها در خروجی ثبت نمی‌شود.
- مرتب‌سازی بر اساس `observed_at DESC` و سپس reverse انجام می‌شود؛ لازم است صحت تقدم زمان بازار در برابر تاریخ داخل payload و ترتیب اصلاح/بازنشر بررسی شود.
- این ماژول مسیر موازی با `AdvancedIndicatorService` و adapter canonical است؛ مصرف‌کنندگان و endpointهای آن هنوز باید ردیابی شوند.

### 17.4 مسیرهای قدیمی mother engine / mother execution
- `mother_engine.py` (159 خط): پیاده‌سازی مجدد SMA/EMA/WMA/RSI/ATR/MACD/Bollinger/OBV/ROC دارد. `save_result()` در خط 149 مستقیماً `sqlite3.connect` می‌زند.
- `mother_execution.py` (808 خط): یک dispatcher مجزا با مجموعه‌ای از فرمول‌های تکراری دارد؛ `IMPLEMENTED` در خط 771 تنها 33 نام را اعلام می‌کند و با موجودی 229 کلید رجیستری یکسان نیست. `persist_result()` در خط 787 مستقیماً SQLite را باز می‌کند و در خطوط 789 به بعد `CREATE TABLE IF NOT EXISTS` اجرا می‌کند؛ این schema ad hoc با قانون migration مرکزی تعارض دارد.
- در `mother_execution.py` شرط `if name == "ORDER_BOOK_IMBALANCE"` دوبار (خطوط 468 و 596) آمده است. شرط دوم به‌دلیل return/dispatch شرط اول در همان نام، مسیر قابل‌دسترسی مستقل ندارد؛ دو پیاده‌سازی با خروجی متفاوت در یک dispatcher نگهداری شده‌اند.
- این دو مسیر قدیمی از نظر اتصال به Database Gateway، versioning، قرارداد خروجی، provenance و migration باید پیش از پذیرش حذف/ادغام/فعال‌سازی بررسی شوند. فعلاً حذف یا refactor انجام نشده است تا call graph و داده‌های ذخیره‌شده مشخص شوند.

### 17.5 کاتالوگ مرجع مادر
`mother_catalog.py` شامل 10 زیربخش 2.1 تا 2.10 و **222 مرجع نام‌گذاری‌شده** است:
2.1=30، 2.2=25، 2.3=20، 2.4=25، 2.5=20، 2.6=20، 2.7=25، 2.8=12، 2.9=20، 2.10=25.
`build_mapped_catalog()` هر مرجع را به کلید رجیستری نگاشت می‌کند و status implemented/not_implemented می‌سازد. وجود 222 ردیف مرجع، به معنی 222 پیاده‌سازی پذیرفته‌شده نیست. تطبیق دقیق تمام 222 مرجع با 229 کلید، ثبت unmapped/ambiguous، و آزمون نگاشت یک‌به‌یک هنوز کامل نشده است.

### 17.6 پوشش آزمون مشاهده‌شده
فایل‌های `tests/test_indicators.py` و `tests/test_indicators_advanced.py` به‌ترتیب 19 و 10 تابع test دارند. فایل‌های Stage 02 از code97 تا code105 آزمون‌های جداگانه دارند، اما تعداد آزمون‌های کم در هر batch، پوشش کامل همه فرمول‌ها/پارامترها/مرزها/داده ناقص را اثبات نمی‌کند. ماتریس test-to-indicator کامل هنوز ساخته نشده است.

### 17.7 وضعیت این حوزه
- موجودی منبع و مسیرهای اصلی import/dispatch بررسی شده‌اند.
- وجود چند موتور موازی و دو مسیر مستقیم SQLite در ماژول‌های قدیمی، نقص معماری قابل پیگیری است.
- صحت ریاضی همه 229 اندیکاتور، تمام نگاشت‌های 222 مرجع، تمام مسیرهای API/UI و اجرای واقعی با داده پذیرفته‌شده هنوز اثبات نشده است.
- این حوزه در Stage 00 همچنان باز است؛ اصلاح معماری و فرمول‌ها به بعد از تکمیل نقشه مصرف‌کننده‌ها و شواهد آزمون موکول می‌شود.



## 18) ممیزی حوزه تحلیل بنیادی — موجودی فعلی و شکاف‌ها

### 18.1 ساختار فایل‌ها و مسئولیت‌ها
10 فایل اصلی `src/fundamentals` بررسی شدند:
- `analysis.py` (99 خط): نسبت‌های مالی، کیفیت سود، مقایسه هم‌گروه و ثبت وضعیت ناقص داده شرکت.
- `catalog.py` (29 خط): کاتالوگ 22 قابلیت Stage 04.
- `engine.py` (1,836 خط): موتور قدیمی/تجمیعی با فازهای 04.1 تا 04.9 و چند نسخه تابع هم‌نام.
- `mapping.py` (50 خط): نرمال‌سازی برچسب و نگاشت ردیف‌های صورت مالی.
- `normalization.py` (105 خط): الزام هویت/منبع/سند/ردیف، واحد/ارز/scale/frequency/period، زمان انتشار و دریافت و adjustment status؛ تبدیل scale انجام می‌شود و currency conversion انجام نمی‌شود.
- `periods.py` (93 خط): اعتبارسنجی دوره، reporting date، unit، currency، frequency، adjustment و timestamp دارای timezone.
- `point_in_time.py` (149 خط): انتخاب آخرین نسخه قابل‌دسترسی در زمان as_of، حذف رکوردهای آینده، conflict detection و ساخت ویژگی‌های PIT.
- `provenance.py` (91 خط): lineage envelope، شناسه اسناد/ردیف‌ها، formula/version و SHA-256.
- `statement_pipeline.py` (224 خط): استخراج CSV/JSON/XLSX، مسیر اختیاری XLS و PDF متنی؛ scanned PDF نیازمند OCR است و PDF متنی فعلاً فقط text extraction می‌دهد، نه ساختاردهی قطعی جدول.
- `__init__.py` (12 خط): export برخی از این توابع؛ همه قابلیت‌های engine در facade عمومی export نشده‌اند.

### 18.2 تحلیل‌های موجود در کد مستقل
`analysis.py` نسبت‌های زیر را محاسبه می‌کند: gross/operating/EBIT/net margin، ROA، ROE، debt-to-equity، debt-to-assets، current/quick/cash ratio، interest coverage، asset/inventory/receivables turnover، free cash flow، operating cash-flow margin، EPS، DPS و working capital. در ورودی ناکافی، مقدار null و وضعیت partial ثبت می‌شود. همچنین earnings-quality diagnostics محدود و peer comparability با کنترل currency/period/frequency و در صورت وجود unit/scale/adjustment دارد. شرکت/صنعت/مدیریت/مالکیت صرفاً داده supplied را نگه می‌دارد و خودش واقعیت شرکت را تولید نمی‌کند.

### 18.3 Stage 04 catalog
کاتالوگ 22 شناسه P04-01 تا P04-22 دارد:
- با وضعیت `implemented`: 14 مورد.
- با وضعیت `awaiting_source` یا `awaiting_dependency`: 8 مورد.
- موارد باز شامل PDF extraction، legacy XLS dependency، source document/row lineage با داده واقعی، peer comparison، ownership، management/governance، competitive/business evidence و industry/market-share evidence هستند.
- این وضعیت‌ها برچسب کاتالوگ‌اند؛ پذیرش مستقل با داده واقعی هنوز لازم است.

### 18.4 موتور بزرگ و خطر نسخه‌های هم‌نام
`engine.py` شامل فازهای اصلی زیر است:
- خطوط 68–153: صورت‌های مالی و EPS/DPS/margins.
- 154–208: وضعیت مالی، نقدینگی، بدهی و پوشش.
- 209–238: مدیریت، مالکیت و رویدادها؛ در عمل ورودی‌های supplied را طبقه‌بندی می‌کند و خود داده بیرونی نمی‌گیرد.
- 239–272: مدل کسب‌وکار، صنعت و رقابت؛ ورودی supplied را به available/partial تبدیل می‌کند.
- 273–475: نسخه نخست `phase_045_fundamental_tasks` و ثبت 12 زیرکار.
- 500–674: concentration، peer comparison و ownership concentration.
- 675–717: تحلیل تاریخی کیفیت.
- 788 به بعد: نسخه دوم `phase_045_fundamental_tasks`؛ تعریف دوم با همان نام، تعریف قبلی را در زمان import جایگزین می‌کند.
- 850–1072: `phase_046_integrated_financial_analysis`.
- 1073–1326: `phase_047_financial_statement_reconciliation`.
- 1327–1607: `phase_048_earnings_quality_analysis`.
- 1608–1836: `phase_049_operating_scenario_analysis`.

وجود دو تعریف هم‌نام `phase_045_fundamental_tasks` و توابع محلی هم‌نام مانند `ratio` و `section` خطر shadowing و دشواری ردیابی دارد. لازم است تمام callerها و قرارداد خروجی هر نسخه ثبت شود؛ فعلاً refactor انجام نشده است.

### 18.5 نقص‌های قابل پیگیری در موتور بنیادی
- `_num` و `_p04_number` در `engine.py`، در بخش‌های بررسی‌شده، boolean را پیش از `float()` رد نمی‌کنند؛ بنابراین True/False می‌تواند به 1.0/0.0 تبدیل شود. در مقابل `analysis.py` و `normalization.py` این ورودی را رد می‌کنند. قرارداد ورودی بین دو موتور ناسازگار است.
- نسبت‌های `_ratio` و `_p04_ratio` در موتور بزرگ، finite بودن خروجی را به‌صورت صریح کنترل نمی‌کنند؛ helper مستقل `analysis.py` کنترل بیشتری دارد.
- `phase_043` و `phase_044` منبع یا داده مستقل واکشی نمی‌کنند؛ فقط داده ورودی را می‌گیرند و وضعیت missing را گزارش می‌کنند.
- کاتالوگ 22 قابلیت با وجود تابع/مرحله‌های بیشتر در موتور، هنوز ماتریس کامل task ↔ function ↔ test ↔ source ↔ output ندارد.
- آزمون‌های اصلی `tests/test_package04_fundamentals.py` شامل 15 test هستند؛ `tests/test_stage08_fundamental_indicator_integration.py` شامل 6 test و نسخه `PACKAGE_04_PAYLOAD/tests/test_package04_fundamentals.py` شامل 12 نام test تکراری از بسته است. این تعداد پوشش سطر‌به‌سطر 1,836 خط موتور یا تمام فازهای 04.1–04.9 را اثبات نمی‌کند.

### 18.6 مرز پذیرش
کدهای normalization، PIT و provenance وجود دارند و بخشی از قراردادهای حفاظتی را اجرا می‌کنند؛ اما تا زمانی که داده‌های واقعی کدال/صورت‌های مالی با شناسه سند و ردیف، زمان انتشار/دریافت، ارز/واحد/scale و وضعیت تعدیل پذیرفته و خروجی هر فاز با آزمون مستقل تطبیق نشود، تحلیل بنیادی end-to-end پذیرفته نیست. Stage 00 این حوزه همچنان باز است.



## 19) ممیزی تحلیل تکنیکال — Stage 03

### 19.1 فایل‌ها و دامنه کد
- `src/technical_analysis/engine.py`: 2,323 خط، 42 تابع/تعریف سطح‌بالا و یک کلاس ورودی؛ شامل اعتبارسنجی OHLCV، swing/pivot، ساختار بازار، کندل، BOS، Fibonacci، gaps، trend، price action، multi-timeframe، relative strength، chart patterns، Elliott، harmonic، support/resistance، breakout/false breakout/pullback، Gann، Andrews pitchfork، channels، supply/demand، FVG، liquidity، order blocks، volume-price، divergence/convergence و cycles.
- `catalog.py`: 30 شناسه مستقل P03-CAP-001 تا P03-CAP-030 و 7 الزام پذیرش اضافی P03-034 تا P03-040.
- `service.py`: سرویس مرکزی با `Database`، اعتبارسنجی provenance، hash ورودی/خروجی و persistence در `technical_analysis_runs`.
- `provenance.py`: منبع/شناسه داده/زمان منبع/دوره ورودی، hash و lineage برای هر output key.
- `cli.py`: مسیر CLI برای سرویس.
- `__init__.py`: export موتور، کاتالوگ و provenance.

### 19.2 تحلیل‌های پیاده‌سازی‌شده در engine
1. ساختار روند و قیمت: trend descriptors، price action context، swing highs/lows، HH/HL/LH/LL/EH/EL، BOS/CHoCH، کندل‌ها و gaps.
2. الگوها: chart patterns، candlestick analysis، Elliott wave candidate، harmonic candidate.
3. سطوح: support/resistance zones، breakout، false breakout، pullback/retest، Fibonacci، Gann، Andrews pitchfork و price channels.
4. ساختار نقدینگی: supply/demand zones، fair value gaps، liquidity pools و order-block candidates.
5. حجم/چرخه/مقایسه: volume-price analysis، divergence، convergence، price cycles، multi-timeframe و relative chart strength.

این موارد عمدتاً محاسبات توصیفی و heuristic هستند؛ catalog محدودیت‌ها را ذکر می‌کند و engine برای این خروجی‌ها trading signal نمی‌سازد. نتایج Elliott/harmonic/order blocks و liquidity candidate نباید بدون برچسب heuristic به‌عنوان تشخیص قطعی بازار عرضه شوند.

### 19.3 اتصال داده و persistence
`TechnicalAnalysisService.analyze()` ورودی OHLCV و provenance را از caller می‌گیرد؛ خودش منبع بازار را fetch نمی‌کند. provenance می‌تواند `provided_unverified` یا `test_fixture` یا `awaiting_source` باشد؛ پس وجود lineage فنی به‌تنهایی پذیرش منبع واقعی نیست. در حالت persistence، شناسه ابزار در جدول مرکزی بررسی می‌شود و نتیجه از Database Gateway ذخیره می‌شود. `history()` خروجی و lineage را بازمی‌خواند.

### 19.4 آزمون و پوشش
`tests/test_technical_analysis.py` شامل **47 test function** است. آزمون‌ها قراردادهای اصلی، برخی موارد insufficient-data، خروجی‌های integrated، محدودیت پارامتر، عدم تولید signal و نیاز VPA به volume را بررسی می‌کنند. با این حال 47 تست، تمام حالات مرزی و صحت علمی/آماری 2,323 خط موتور را اثبات نمی‌کند؛ هیچ شواهدی از ارزیابی روی مجموعه داده واقعی پذیرفته‌شده در این بررسی به دست نیامد.

### 19.5 شکاف‌های باز
- تطبیق دقیق تمام 30 capability و 7 acceptance item با تابع، output، تست و مصرف‌کننده UI/API باید کامل شود.
- multi-timeframe و benchmark comparison به ورودی هم‌تراز caller متکی‌اند؛ تقویم و alignment از این engine به‌تنهایی تضمین نمی‌شود.
- Elliott/harmonic/Gann/Andrews و chart-pattern خروجی‌های candidate/heuristic هستند؛ برای پذیرش واقعی به fixtureهای برچسب‌خورده مستقل و آزمون false-positive/false-negative نیاز دارند.
- service provenance را از caller می‌گیرد؛ اتصال end-to-end به Source Registry و پذیرش feed واقعی باید اثبات شود.
- Stage 03 در Stage 00 هنوز پذیرفته نشده است.



## 20) ممیزی تحلیل‌های کلان، احساسات و مالی رفتاری

### 20.1 تحلیل کلان — Stage 06
- `src/macro/catalog.py` دارای **28 شاخص** در حوزه تورم/CPI/PPI، نرخ‌ها، منحنی بازده، GDP، نقدینگی، FX، بودجه/بدهی، تجارت، PMI/اشتغال و کالا/اوراق است. این کاتالوگ قرارداد تعریف می‌کند، نه داده مشاهده‌شده.
- `src/macro/engine.py` (309 خط) شامل نرخ بهره واقعی، YoY change، correlation/rolling correlation، beta، yield-curve slope، rate differential، inflation-adjusted return، intermarket correlation matrix، exact-period alignment، lagged correlation، shock-transmission association و derived macro metrics است. موتور صریحاً ادعای causality نمی‌کند.
- `src/macro/repository.py` (359 خط) از Database Gateway استفاده می‌کند و ثبت سری/مشاهده/release، coverage، awaiting sources، transmission persistence و health check دارد.
- `tests/test_stage06_macro.py` شامل **22 test** است و source provenance، زمان timezone-aware، idempotency، alignment بدون interpolation، فرکانس، lag direction، عدم ساخت داده و health/coverage را می‌سنجد.
- **شکاف:** وجود 28 شاخص به معنی اتصال feed نیست. source registration تا زمانی که هویت/مجوز/کیفیت/تاریخچه واقعی اثبات نشود، awaiting_source است. helper عمومی `_s` و چند تابع ساده نرخ، boolean را قبل از float conversion رد نمی‌کنند؛ ورودی bool ممکن است عدد تلقی شود. این قرارداد با `_macro_scalar` ناسازگار است. بررسی همه فرمول‌ها و واحدهای ورودی/خروجی هنوز لازم است.

### 20.2 تحلیل احساسات — Stage 09
- `market_sentiment/engine.py` یک baseline واژه‌نامه‌ای فارسی/انگلیسی دارد؛ normalize/tokenize، score/label/confidence heuristic، استخراج regex برای ticker/currency/financial metrics/events/organizations/persons، fingerprint/dedup، source credibility heuristic، transcript segmentation و calibration metrics.
- `connectors.py` از RSS/Atom، JSON feed و CSV/JSON فایل استفاده می‌کند و پاسخ HTTP را محدود می‌کند؛ fetch از `urllib.request` انجام می‌شود.
- `nlp.py` یک provider اختیاری مبتنی بر تنظیمات محیطی دارد؛ این مسیر با baseline لغت‌نامه‌ای یکی نیست و باید provider/مدل/نسخه/هزینه/داده ارسالی و نتیجه calibration جداگانه ثبت شود.
- `service.py` با Database Gateway کار می‌کند و typed observations، survey/fund-flow/positioning/earnings-call، LLM runs، calibration و history را مدیریت می‌کند.
- `source_governance.py` و `source_runtime.py` کنترل حقوق/terms/consent و runtime source check دارند؛ برای شبکه‌های اجتماعی در صورت نبود مجوز scoped، fail-closed عمل می‌کنند.
- `tests/test_stage09_market_sentiment.py` شامل **22 test** است؛ RSS، dedup، NER، consent، terms، runtime source verification و typed JSON را پوشش می‌دهد.
- **شکاف:** واژه‌نامه baseline مدل زبانی معتبر یا calibrated تلقی نمی‌شود؛ confidence آن heuristic است. entity extraction با regex محدود است و entity resolution قطعی نیست. source credibility امتیاز heuristic است، نه حقیقت‌سنجی. نیازمند داده برچسب‌خورده، آزمون فارسی/انگلیسی، نسخه واژه‌نامه/model registry، drift/calibration و feed واقعی پذیرفته‌شده است.

### 20.3 مالی رفتاری — Stage 16
- `behavioral_finance/engine.py` نه موضوع رفتاری را تعریف می‌کند: loss aversion، confirmation، anchoring، overconfidence، herd behavior، recency، availability، disposition و mental accounting؛ شناسه 16.10 را unresolved نگه می‌دارد.
- `master_catalog.py` همان 9 مورد تأییدشده و یک مرجع ناقص 16.10 را نگه می‌دارد؛ evidence نیازمند source و observed_at است و score/confidence باید در بازه [0,1] باشند.
- `repository.py` ذخیره/فهرست evidence را فراهم می‌کند.
- `tests/test_stage16_behavioral.py` شامل **4 test** برای unresolved master reference، الزام source/timestamp، score bounds و عدم ادعای diagnosis است.
- **شکاف:** `engine.assess_biases()` مسیر مستقیمی است که فقط evidence dict و score را می‌خواند و validator سخت‌گیر `master_catalog.validate_evidence()` را در خود صدا نمی‌زند؛ بنابراین دو مسیر ورودی با سطح کنترل متفاوت وجود دارد. همچنین 16.10 تا دریافت متن canonical مادر نباید نام‌گذاری یا تفسیر شود. این خروجی توصیفی است و نباید تشخیص روان‌شناختی یا سیگنال معاملاتی تلقی شود.



## 21) ممیزی AI/ML و Stage 08 — کد موجود در برابر پذیرش واقعی

### 21.1 موجودی زیرسامانه‌ها
درخت `src/ai_ecosystem` شامل 39 فایل Python در زیرحوزه‌های زیر است:
- inventory/capabilities/runtime profile: `catalog`, `capabilities`, `installation`;
- dataset construction and acceptance: `datasets`, `data_acceptance`, `source_readiness`;
- feature engineering/selection: `features/engineering`, `features/selection`;
- temporal evaluation: chronological holdout, walk-forward, purged splits, horizon-purged splits;
- metrics/calibration/drift/regimes/monitoring;
- model wrappers: classical, deep learning, reinforcement learning و optional AutoML/SHAP/LIME/Optuna;
- workflows, research pipeline, explainability, model cards/fingerprints;
- persistent model lifecycle, promotion/rollback;
- central SQLite integration, serving registry/API و project dashboard.

### 21.2 داده و ساخت dataset
- `Stage08ProjectIntegration.source_inventory()` و `load_market_dataset()` فقط از Database Gateway و queryهای read-only برای خواندن observationها استفاده می‌کنند؛ منبع، instrument، observation_type و field mapping باید صریح باشد.
- timestampهای timezone-naive رد می‌شوند؛ داده ناقص در حالت پیش‌فرض باعث توقف می‌شود و فقط با policy صریح `drop_rows` حذف می‌شود.
- `datasets.py` مسیر forward-return و hybrid market/fundamental دارد؛ بخش بنیادی به Point-in-Time selector وابسته است.
- `data_acceptance.py` یک gate سخت‌گیر جداگانه دارد: source authorization، calendar، price basis، feature schema، target definition/horizon، timestamp alignment، target alignment و hash را کنترل می‌کند.
- **شکاف مهم:** مسیر `train_from_market_observations()` در `project_integration.py`، پیش از `train_chronological()`، `assess_research_dataset()` را فراخوانی نمی‌کند. بنابراین وجود dataset acceptance gate در کد، به معنی اجباری بودن آن در همه مسیرهای training نیست. در این مسیر target horizon اختیاری است؛ در صورت ارائه، purge gap کنترل می‌شود، اما source authorization/calendar/price basis از این تابع به‌صورت اجباری اخذ نمی‌شود.

### 21.3 مدل، ارزیابی و lifecycle
- `modeling.py` fingerprint، model card و optional estimator fitting را فراهم می‌کند.
- `evaluation/splits.py` chronological holdout، walk-forward و purged split را دارد؛ `temporal_validation.py` horizon-purged split اضافه می‌کند.
- metrics شامل regression/classification؛ calibration شامل Brier/ECE و threshold diagnostics؛ drift شامل PSI/mean shift؛ monitoring وضعیت health را جدا می‌کند.
- `model_lifecycle.py` candidate را در برابر baseline با dataset hash و test window یکسان، purge gap، target horizon، test sample count، source authorization و metric direction بررسی می‌کند؛ promote/rollback نیازمند approved=True است و order execution را false نگه می‌دارد.
- `project_integration.py` مدل را در مسیر محلی `models/stage08` به‌صورت pickle ذخیره می‌کند؛ loader مسیر را به این پوشه محدود و SHA-256 را قبل از `pickle.load` بررسی می‌کند. قرارداد صریح آن trusted-local-only است؛ hash به‌تنهایی امن‌بودن pickle غیرقابل‌اعتماد را ثابت نمی‌کند.

### 21.4 API و dashboard
`serving/project_app.py` اپ پایدار بزرگ با endpointهای health/models/monitor/research snapshot/lifecycle/source readiness/data quality/feature snapshot/backtest preview/portfolio risk/strategy/paper simulation/observability را دارد. این endpointها باید جداگانه از نظر authentication، authorization، input schema و عدم دسترسی به real-order route ممیزی شوند. `serving/app.py` یک اپ ساده‌تر مستقل است؛ مسیر deploy واقعی باید با Docker/entrypoint تطبیق داده شود و دو اپ نباید با یکدیگر اشتباه شوند.

### 21.5 آزمون و وضعیت شواهد
- در 15 فایل آزمون Stage 08 که بررسی شدند، مجموعاً **93 تابع test** وجود دارد؛ به‌علاوه `tests/test_temporal_splits.py` سه تست دارد؛ جمع مشاهده‌شده **96 test function** است.
- تست‌ها قراردادهای dataset، source readiness، PIT، temporal split، lifecycle، calibration، drift، API و dashboard را پوشش می‌دهند.
- `CURRENT_EXECUTION_STATE.md` در مخزن، آخرین گزارش دستگاهی ثبت‌شده را مربوط به 2026-12-14 می‌داند و برای آن observation_count=0 / SOURCE_ACCEPTANCE=AWAITING_SOURCE / INFRASTRUCTURE_ACCEPTANCE=AWAITING_INFRASTRUCTURE ثبت کرده است. گزارش جدید پس از تغییر profiler در 2026-12-22 در آن سند وجود ندارد؛ بنابراین مقدار صفر را نباید به‌عنوان وضعیت امروز تلقی کرد، اما پذیرش جدید نیز بدون اجرای read-only profiler روی SQLite واقعی اثبات نشده است.
- CI جدیدترین HEAD شاخه ممیزی در این بررسی هنوز pending بود؛ Termux و SQLite عملیاتی NOT_RUN.

### 21.6 نتیجه
Stage 08 از نظر کد، اجزای متعددی برای dataset, feature, temporal validation, metrics, lifecycle و API دارد؛ اما مسیرهای آموزش یکسان gate نمی‌شوند و داده واقعی/پذیرفته‌شده، اجرای دستگاهی و OOS مستقل هنوز شواهد لازم را ندارند. Stage 08 همچنان IN_PROGRESS است و Stage 00 نیز باز می‌ماند.



## 22) ممیزی کمی، ارزش‌گذاری، ریسک، پرتفوی، مشتقات و شبیه‌سازی

### 22.1 تحلیل کمی — Stage 07
`src/quantitative/engine.py` (224 خط) شامل AR/MA/ARMA/ARIMA، GARCH، VAR/VECM، Engle-Granger، PCA، factor analysis/PCR، Markov transition، Gaussian HMM، Kalman filter، EVT tail، Gaussian copula، Bayesian normal mean، panel fixed effects و cross-sectional regression است. `repository.py` (23 خط) اجرای تحلیل‌ها را از Database Gateway ذخیره/بازیابی می‌کند. آزمون `tests/test_stage07_quantitative.py` شامل 8 test است.
- **وضعیت:** کد مدل‌های آماری/اقتصادسنجی وجود دارد؛ صحت تخمین، انتخاب order، stationarity، residual diagnostics، uncertainty و رفتار نمونه کوچک باید جداگانه بررسی شود. وجود تابع به معنی مدل fit‌شده روی داده واقعی نیست.

### 22.2 ارزش‌گذاری — Stage 05
`src/valuation/engine.py` (1,342 خط) روش‌های DCF-FCFF/FCFE، DDM/Gordon، residual income، multiples، comparable companies، precedent transactions، SOTP، asset-based، liquidation، enterprise value، EVA، sensitivity/scenario و multi-stage DDM را شامل می‌شود. `integration.py` (217 خط) input lineage، peer-set filtering، context controls و cross-method dispersion دارد. آزمون‌های اصلی ارزش‌گذاری و ادغام 13 test در `test_package05_valuation_integration.py` دارند.
- دو تابع `valuation_sensitivity` در خطوط 527 و 772 و دو تابع `valuation_scenarios` در خطوط 544 و 963 تعریف شده‌اند؛ تعریف دوم هر نام، نسخه اول را shadow می‌کند.
- موتور پایه `_f()` در خط 4 مقدار bool را قبل از float conversion رد نمی‌کند، درحالی‌که extension helper `_v_number()` آن را رد می‌کند؛ قرارداد validation یکسان نیست.
- مدل‌های valuation فقط با ورودی‌های صریح محاسبه می‌شوند؛ قیمت/peer/forecast واقعی از وجود این توابع حاصل نمی‌شود. تطبیق currency/unit/period و source lineage برای پذیرش خروجی ضروری است.

### 22.3 بازار هوشمند، رویداد و صنعت
- `market_intelligence/events.py` شامل event normalization/classification، surprise، event window، abnormal/CAR، overlap، source reliability، reaction و calendar است.
- `event_study.py` پنجره رویداد را بر اساس timestamp واقعی و اولین مشاهده پس از event می‌سازد.
- `industry.py` شامل lifecycle، Porter five forces، value chain، SWOT/PESTEL، market share، pricing power، capacity utilization، export/input-cost ratios، HHI، peer comparison، stakeholder map و development pipeline است.
- `microstructure.py` شامل order book validation، spread/midpoint/microprice، depth، imbalance، trade/volume imbalance، VWAP/TWAP، shortfall/slippage/participation/market impact، volume/market profile، auction imbalance، liquidity و quality diagnostics است.
- `service.py` و `event_repository.py` persistence را با Database Gateway انجام می‌دهند.
- `tests/test_market_intelligence.py` شامل 14 test است.
- **شکاف:** محاسبات orderbook/trade/microstructure فقط با داده واقعی سطح سفارش/معامله معتبرند؛ OHLCV جایگزین آن‌ها نیست. تشخیص iceberg/hidden liquidity در کد به‌صورت وضعیت availability/diagnostic است و بدون order-level feed نباید به‌عنوان مشاهده قطعی ارائه شود. industry/peer/event outputs به source evidence نیاز دارند.

### 22.4 Backtest — دو موتور موازی
- `src/backtest/engine.py` موتور ساده‌تر قیمت/سیگنال/fee/slippage، metrics، drawdown، walk-forward و benchmark comparison دارد. signal timing آن می‌گوید signal[i] روی بازده price[i] تا price[i+1] اعمال می‌شود؛ در صورت تولید signal با اطلاعات close همان bar باید زمان دسترسی و زمان اجرا مستقل کنترل شود. profit_factor در نبود loss می‌تواند `inf` برگرداند و این با JSON finite سازگار نیست.
- `src/backtesting/engine.py` مسیر تحقیقاتی جداگانه است: timestamp timezone-aware، stable instrument identity/source_id، هم‌ترازی کامل universe، raw/adjusted price basis، adjustment provenance، سیگنال روی bar t و شبیه‌سازی اجرا در next-bar open، fee/slippage/impact و manifest hash. خروجی صریحاً order_submission و brokerage_connection را false می‌کند.
- `corporate_actions.py` فقط با پوشش و reference صریح، factor convention و زمان‌های معتبر اقدام شرکتی، تعدیل قیمت را اعمال می‌کند.
- `validation.py` در موتور قدیمی validation تاریخچه/زمان سیگنال/perturbation/universe/sensitivity را دارد.
- **شکاف:** وجود دو موتور با قرارداد زمان‌بندی و provenance متفاوت، خطر انتخاب مسیر اشتباه دارد. باید تمام callerها، APIها، گزارش‌ها و persistenceها ردیابی و یک مسیر canonical انتخاب شود؛ حذف یا ادغام هنوز انجام نشده است. آزمون‌های مرتبط در دو فایل backtest شامل 4 و 6 test و بسته جدید تحقیقاتی 6 test هستند.

### 22.5 ریسک و پرتفوی
- `risk/engine.py`: volatility، drawdown، historical VaR/ES، stress test، concentration و risk report.
- `risk/operational.py`: credit/liquidity/operational/counterparty exposure، risk limits، monitoring، integrated report و repository. Stage 13 طبق دستور مالک برای انتهای برنامه محفوظ است؛ وجود کد/5 test به معنی شروع پذیرش مرحله نیست.
- `portfolio/engine.py`: normalize weights، weighted return، variance/volatility، diversification، rebalance trades، attribution و stress.
- `portfolio/analytics.py`: CAPM beta، active share، tracking error، Fama-French 3-factor و factor style allocation.
- `portfolio/optimization.py`: equal weight، min variance، max Sharpe، risk parity و Black-Litterman posterior.
- `portfolio/research_risk.py`: covariance، risk contribution، bounded-simplex risk budgeting، constraints و stress scenarios.
- آزمون‌های Stage 14 و batch19 به‌ترتیب 16 و 5 test دارند.
- **شکاف:** optimizerها نیازمند بازده/benchmark/constraint واقعی و کنترل look-ahead هستند؛ خروجی به‌تنهایی تخصیص پذیرفته‌شده یا مدیریت ریسک عملیاتی نیست. Stage 13 همچنان طبق برنامه رزرو است.

### 22.6 Strategy و Virtual Paper Trading
- `strategy/contracts.py` زمان/داده/سیگنال را اعتبارسنجی می‌کند؛ `rules.py` snapshot وزن‌ها را می‌سازد؛ `adapter.py` سیگنال را به ورودی backtest تبدیل می‌کند؛ `attribution.py` بازده را با snapshot قبلی و lineage تحلیل می‌کند.
- `paper_trading/fill_simulator.py` rebalance مجازی و هزینه/ریسک را شبیه‌سازی می‌کند؛ `ledger.py` زنجیره hash، idempotency، cash/position و reconciliation را نگه می‌دارد؛ `risk_limits.py` حدود virtual portfolio را بررسی می‌کند.
- آزمون‌های strategy شامل 5 test و virtual paper trading شامل 7 test هستند.
- **مرز قطعی:** این مسیر virtual/paper simulation است؛ نباید به broker/exchange سفارش واقعی متصل شود.

### 22.7 مشتقات
`derivatives/engine.py` و `pricing.py` شامل Black-Scholes، put-call parity، Greeks، implied volatility، futures basis/curve، volatility skew، forward و swap rate و hedge units هستند. `market_data.py` قرارداد option/volatility surface/term structure را validate می‌کند. آزمون Stage 15 شامل 10 test است.
- **شکاف:** این‌ها مدل‌های قیمت‌گذاری روی ورودی supplied هستند؛ chain/contract/volatility surface واقعی و منبع‌دار در این ممیزی اثبات نشده است. واحد نرخ، expiry/time-to-maturity، dividend/carry، settlement و market convention باید با قرارداد بازار مشخص شوند.

### 22.8 جمع‌بندی این حوزه‌ها
کدهای محاسباتی در کمی، valuation، market intelligence، backtesting، portfolio، risk، strategy، paper simulation و derivatives وجود دارند. اما دوگانگی موتورهای backtest/valuation و وابستگی عمده به داده ورودی/منبع پذیرفته‌شده، مانع اعلام تکمیل end-to-end است. تمام این حوزه‌ها همچنان در ممیزی Stage 00 هستند؛ هیچ مرحله‌ای صرفاً با وجود فایل یا test function تکمیل اعلام نمی‌شود.

