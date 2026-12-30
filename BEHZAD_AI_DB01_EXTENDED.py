#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DB-01 read-only SQLite audit for BEHZAD_AI (Termux / Python 3).

The original database is only opened as ordinary bytes for a guarded copy;
SQLite is used solely against that temporary copy. No project code or network.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

SOURCE = Path('/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3')
DEST_DIR = Path('/storage/emulated/0/Download')
COPY_CHUNK = 1024 * 1024
RESERVE_MIN = 64 * 1024 * 1024
QUICK_FK_TIMEOUT = 300.0
QUICK_EXTENDED_TIMEOUT = 1800.0
COUNT_QUERY_TIMEOUT = 8.0
COUNT_TOTAL_TIMEOUT = 120.0
MAX_COUNT_TABLES = 1500
MAX_CHECK_DETAILS = 50
PROGRESS_OPS = 1000

class AuditError(Exception):
    pass


def say(text: str) -> None:
    print(text, flush=True)


def stat_signature(path: Path):
    """Identity/metadata used only to detect ordinary concurrent changes."""
    try:
        s = path.stat()
        return (True, s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    except FileNotFoundError:
        return (False,)


def source_inventory(source: Path):
    # A rollback journal can contain pending recovery state. Do not guess at it.
    journal = Path(str(source) + '-journal')
    if stat_signature(journal)[0]:
        raise AuditError('فایل journal فعال/باقی‌مانده دیده شد؛ برای جلوگیری از برداشت ناسازگار، ممیزی متوقف شد.')
    return {
        'db': stat_signature(source),
        'wal': stat_signature(Path(str(source) + '-wal')),
    }


def format_bytes(n: int) -> str:
    return f'{n:,} بایت ({n / (1024 * 1024):.1f} MiB)'


def safe_copy_pair(source: Path, temp_dir: Path) -> tuple[Path, dict]:
    """Copy DB and optional WAL as bytes, rejecting observed changes.

    This detects ordinary changes during copying, but cannot promise an atomic
    SQLite snapshot in the absence of a filesystem snapshot/quiesced writer.
    """
    before = source_inventory(source)
    if not before['db'][0]:
        raise AuditError(f'فایل دیتابیس پیدا نشد: {source}')
    if source.is_symlink() or not source.is_file():
        raise AuditError('مسیر دیتابیس باید فایل عادی و غیر symlink باشد.')
    if before['db'][3] <= 0:
        raise AuditError('فایل دیتابیس خالی است؛ کپی و ممیزی متوقف شد.')
    total = before['db'][3] + (before['wal'][3] if before['wal'][0] else 0)
    free = shutil.disk_usage(temp_dir).free
    reserve = max(RESERVE_MIN, total // 20)
    if free < total + reserve:
        raise AuditError(f'فضای خالی ناکافی است: لازم حدود {format_bytes(total + reserve)} با احتساب حاشیه؛ موجود {format_bytes(free)}.')

    dest = temp_dir / source.name
    copied = {}
    for label, src in [('db', source), ('wal', Path(str(source) + '-wal'))]:
        expected = before[label]
        if not expected[0]:
            continue
        target = Path(str(dest) + '-wal') if label == 'wal' else dest
        amount = 0
        flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
        fd = os.open(str(src), flags)
        st = os.fstat(fd)
        opened_sig = (True, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        if opened_sig != expected:
            os.close(fd)
            raise AuditError(f'{label} از زمان بررسی تا بازشدن تغییر کرد؛ کپی رد شد.')
        with os.fdopen(fd, 'rb') as fin, target.open('xb') as fout:
            while True:
                chunk = fin.read(COPY_CHUNK)
                if not chunk:
                    break
                fout.write(chunk)
                amount += len(chunk)
            fout.flush()
            os.fsync(fout.fileno())
        if amount != expected[3]:
            raise AuditError(f'حجم {label} هنگام کپی با اندازه پیش از کپی برابر نبود.')
        copied[label] = amount

    after = source_inventory(source)
    if before != after:
        raise AuditError('مشخصات فایل دیتابیس یا WAL حین کپی تغییر کرد؛ کپی رد شد و ممیزی اجرا نشد.')
    # Recheck copied byte lengths before opening SQLite.
    if dest.stat().st_size != copied.get('db'):
        raise AuditError('اندازه کپی دیتابیس در بازبینی نهایی ناهماهنگ است.')
    wal_dest = Path(str(dest) + '-wal')
    if before['wal'][0] and (not wal_dest.exists() or wal_dest.stat().st_size != copied.get('wal')):
        raise AuditError('اندازه کپی WAL در بازبینی نهایی ناهماهنگ است.')
    return dest, {'db_bytes': copied['db'], 'wal_bytes': copied.get('wal', 0), 'wal_present': before['wal'][0]}


def ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def one_value(conn, sql: str):
    cur = conn.execute(sql)
    row = cur.fetchone()
    return row[0] if row else None


def run_bounded(conn: sqlite3.Connection, sql: str, timeout: float):
    deadline = time.monotonic() + timeout
    conn.set_progress_handler(lambda: 1 if time.monotonic() >= deadline else 0, PROGRESS_OPS)
    try:
        cur = conn.execute(sql)
        rows = cur.fetchall()
        return rows, None
    except sqlite3.Error as exc:
        return None, str(exc).replace('\n', ' ')[:500]
    finally:
        conn.set_progress_handler(None, 0)


def foreign_key_summary(conn, timeout):
    deadline = time.monotonic() + timeout
    conn.set_progress_handler(lambda: 1 if time.monotonic() >= deadline else 0, PROGRESS_OPS)
    total, details, error = 0, [], None
    try:
        for row in conn.execute('PRAGMA foreign_key_check'):
            total += 1
            if len(details) < MAX_CHECK_DETAILS:
                details.append(row)
    except sqlite3.Error as exc:
        error = str(exc).replace('\n', ' ')[:500]
    finally:
        conn.set_progress_handler(None, 0)
    return total, details, error


def table_count(conn, name: str, deadline: float):
    remaining = min(COUNT_QUERY_TIMEOUT, deadline - time.monotonic())
    if remaining <= 0:
        return None, 'بودجه زمانی کلی شمارش تمام شد.'
    rows, error = run_bounded(conn, f'SELECT count(*) FROM {ident(name)}', remaining)
    if error:
        return None, error
    return int(rows[0][0]), None


def audit_copy(copy_path: Path) -> list[str]:
    """Run metadata-only checks on a copied database and return report lines."""
    uri = 'file:' + quote(str(copy_path.resolve()), safe='/') + '?mode=ro'
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    lines = []
    try:
        conn.execute('PRAGMA query_only=ON')
        lines += ['[SQLite / حالت فقط‌خواندنی]', 'query_only=ON؛ فقط روی کپی موقت.',
                  f'user_version={one_value(conn, "PRAGMA user_version")}; application_id={one_value(conn, "PRAGMA application_id")}; schema_version={one_value(conn, "PRAGMA schema_version")}']

        quick, err = run_bounded(conn, 'PRAGMA quick_check', QUICK_EXTENDED_TIMEOUT)
        if err:
            lines.append(f'quick_check: ناموفق/ناتمام: {err}')
        else:
            details = [str(r[0]) for r in quick]
            ok = len(details) == 1 and details[0].lower() == 'ok'
            lines.append(f'quick_check: {"OK" if ok else "یافته/خطا"}؛ تعداد خروجی={len(details)}')
            for detail in details[:MAX_CHECK_DETAILS]:
                lines.append('  ' + detail.replace('\n', ' ')[:500])
            if len(details) > MAX_CHECK_DETAILS:
                lines.append(f'  ... {len(details) - MAX_CHECK_DETAILS} مورد دیگر نمایش داده نشد (تعداد کامل محاسبه شد).')

        fk_total, fk_rows, fk_err = foreign_key_summary(conn, QUICK_FK_TIMEOUT)
        if fk_err:
            lines.append(f'foreign_key_check: ناموفق/ناتمام: {fk_err}؛ موارد یافت‌شده تا توقف={fk_total}')
        else:
            lines.append(f'foreign_key_check: {"OK" if not fk_total else "تخلف پیدا شد"}؛ تعداد={fk_total}')
        for row in fk_rows:
            lines.append('  ' + ' | '.join(str(v) for v in row))
        if fk_total > MAX_CHECK_DETAILS:
            lines.append(f'  ... {fk_total - MAX_CHECK_DETAILS} مورد دیگر نمایش داده نشد.')

        objects = conn.execute("SELECT type, name, tbl_name FROM sqlite_master WHERE type IN ('table','view','index','trigger') ORDER BY type, name").fetchall()
        tables = [r[1] for r in objects if r[0] == 'table']
        views = [r[1] for r in objects if r[0] == 'view']
        indexes = [r[1] for r in objects if r[0] == 'index']
        triggers = [r[1] for r in objects if r[0] == 'trigger']
        lines += ['', f'[فهرست ساختار] tables={len(tables)}؛ views={len(views)}؛ indexes={len(indexes)}؛ triggers={len(triggers)}']
        lines.append('نام‌ها/ستون‌ها کامل درج می‌شوند؛ هیچ ردیف داده یا مقدار ستونی خوانده نشده است.')

        # Row counts are bounded per table and by one overall wall-clock budget.
        count_deadline = time.monotonic() + COUNT_TOTAL_TIMEOUT
        count_tables = tables[:MAX_COUNT_TABLES]
        lines.append(f'[تعداد ردیف جدول‌ها] سقف جدول={MAX_COUNT_TABLES}؛ مهلت هر جدول={COUNT_QUERY_TIMEOUT:.0f}s؛ بودجه کلی={COUNT_TOTAL_TIMEOUT:.0f}s')
        counts = {}
        for name in count_tables:
            count, error = table_count(conn, name, count_deadline)
            counts[name] = count
            lines.append(f'  {name}: {count if count is not None else "نامشخص"}' + (f' [خطا/مهلت: {error}]' if error else ''))
            if time.monotonic() >= count_deadline:
                # Mark the rest explicitly rather than implying success.
                for rest in count_tables[len(counts):]:
                    counts[rest] = None
                    lines.append(f'  {rest}: نامشخص [بودجه زمانی کلی تمام شد؛ اجرا نشد]')
                break
        if len(tables) > MAX_COUNT_TABLES:
            lines.append(f'  هشدار: شمارش {len(tables) - MAX_COUNT_TABLES} جدول انجام نشد؛ از سقف {MAX_COUNT_TABLES} بیشتر بود.')

        lines.append('[ستون‌ها / نوع داده / FK / شاخص‌ها]')
        for name in tables:
            lines.append(f'جدول {name}:')
            try:
                cols = conn.execute(f'PRAGMA table_xinfo({ident(name)})').fetchall()
                if not cols:
                    lines.append('  ستون‌ها: نامشخص (PRAGMA خروجی نداد)')
                for c in cols:
                    # cid,name,type,notnull,dflt_value,pk,hidden
                    lines.append(f'  ستون {c[1]} | نوع={c[2] or "(خالی)"} | notnull={c[3]} | pk={c[5]} | hidden={c[6]}')
                fks = conn.execute(f'PRAGMA foreign_key_list({ident(name)})').fetchall()
                if fks:
                    for fk in fks:
                        # id,seq,table,from,to,on_update,on_delete,match
                        lines.append(f'  FK id={fk[0]} seq={fk[1]} {fk[3]} -> {fk[2]}.{fk[4]} | update={fk[5]} delete={fk[6]} match={fk[7]}')
                else:
                    lines.append('  FK: ندارد')
                idxs = conn.execute(f'PRAGMA index_list({ident(name)})').fetchall()
                if not idxs:
                    lines.append('  شاخص: ندارد')
                for idx in idxs:
                    # seq,name,unique,origin,partial
                    iname = idx[1]
                    ixcols = conn.execute(f'PRAGMA index_xinfo({ident(iname)})').fetchall()
                    parts = []
                    for x in ixcols:
                        # seqno,cid,name,desc,coll,key; cid<0 denotes rowid/expression
                        if x[5]:
                            parts.append(f'{x[2] if x[2] is not None else "(expression/rowid)"}{" DESC" if x[3] else ""}')
                    lines.append(f'  شاخص {iname} | unique={idx[2]} origin={idx[3]} partial={idx[4]} | columns={", ".join(parts) if parts else "(نامشخص)"}')
            except sqlite3.Error as exc:
                lines.append(f'  خطای خواندن فراداده: {str(exc).replace(chr(10), " ")[:500]}')

        migration_candidates = []
        terms = ('migration', 'alembic_version', 'django_migrations', 'flyway_schema_history', 'goose_db_version', 'schema_version')
        for name in tables:
            low = name.lower()
            if any(term in low for term in terms):
                migration_candidates.append(name)
        lines += ['', '[فراداده مهاجرت schema]', f'جدول‌های احتمالی بر اساس نام (بدون خواندن محتوای ردیف‌ها): {", ".join(migration_candidates) if migration_candidates else "پیدا نشد"}',
                  'user_version و application_id در ابتدای گزارش ثبت شدند؛ این بخش فقط فراداده/ستون‌ها و شمارش تجمیعی است.']
    finally:
        conn.close()
    return lines


def write_report(dest_dir: Path, lines: list[str]) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    base = f'BEHZAD_AI_DB01_EXTENDED_{stamp}'
    text = '\n'.join(lines).rstrip() + '\n'
    # Exclusive creation prevents overwriting any prior report.
    for i in range(10000):
        name = f'{base}.txt' if i == 0 else f'{base}_{i}.txt'
        path = dest_dir / name
        try:
            with path.open('x', encoding='utf-8', newline='\n') as f:
                f.write(text)
            return path
        except FileExistsError:
            continue
    raise AuditError('نام یکتای گزارش پیدا نشد؛ هیچ گزارشی بازنویسی نشد.')


def run_audit(source: Path = SOURCE, dest_dir: Path = DEST_DIR) -> tuple[Path | None, list[str]]:
    lines = [
        'گزارش ممیزی DB-01 فقط‌خواندنی',
        f'زمان محلی اجرا: {datetime.now().astimezone().isoformat(timespec="seconds")}',
        f'مسیر منبع: {source}',
        'روش: کپی بایتی دیتابیس و WAL (در صورت وجود) به پوشه موقت؛ SQLite فقط روی کپی read-only/query_only اجرا می‌شود.',
        'محدودیت مهم: بررسی pre/post stat اندازه/شناسه/زمان فایل تغییرات معمول را می‌گیرد، اما به‌تنهایی تضمین snapshot اتمی در برابر نویسنده همزمان نمی‌دهد. برای snapshot دقیق باید نویسنده متوقف یا snapshot فایل‌سیستم استفاده شود.',
        'هیچ کد پروژه، migration، شبکه، مقدار رکورد یا داده حساس اجرا/خوانده نمی‌شود.',
    ]
    say('شروع DB-01: فقط‌خواندنی؛ فایل اصلی با SQLite باز نمی‌شود.')
    try:
        if not source.exists():
            raise AuditError(f'مسیر منبع وجود ندارد: {source}')
        parent = source.parent
        if not parent.is_dir():
            raise AuditError('پوشه دیتابیس در دسترس نیست.')
        with tempfile.TemporaryDirectory(prefix='.db01_readonly_', dir=str(parent)) as tmp:
            temp_dir = Path(tmp)
            say('بررسی فضای خالی و کپی موقت دیتابیس/WAL...')
            copy_path, copied = safe_copy_pair(source, temp_dir)
            lines += ['', '[کپی موقت]', f'database={format_bytes(copied["db_bytes"])}; WAL موجود={copied["wal_present"]}; WAL={format_bytes(copied["wal_bytes"])}',
                      'WAL/کپی در حال تغییر رد می‌شود؛ فایل SHM کپی نمی‌شود (فایل هماهنگی موقت SQLite است).']
            say('کپی پایدار از نظر stat؛ بررسی SQLite روی کپی آغاز شد (تا ۳۰ دقیقه برای quick_check و ۵ دقیقه برای بررسی کلید خارجی)...')
            lines.extend(audit_copy(copy_path))
        lines += ['', 'پایان: پوشه کپی موقت پس از ممیزی پاکسازی شد؛ فایل منبع دست‌نخورده باقی ماند.']
        say('بررسی تمام شد؛ ساخت گزارش متنی...')
        report = write_report(dest_dir, lines)
        say(f'گزارش آماده است: {report}')
        return report, lines
    except Exception as exc:
        lines += ['', '[توقف امن / خطا]', f'{type(exc).__name__}: {str(exc).replace(chr(10), " ")[:1000]}',
                  'ممیزی کامل نشده است؛ نتیجه را موفق تلقی نکنید. منبع از طریق SQLite باز یا تغییر داده نشد.']
        say(f'خطا؛ ممیزی کامل نشد: {exc}')
        try:
            report = write_report(dest_dir, lines)
            say(f'گزارش خطا: {report}')
            return report, lines
        except Exception as report_exc:
            say(f'ساخت گزارش هم ناموفق بود: {report_exc}')
            return None, lines


def main() -> int:
    report, lines = run_audit()
    return 0 if report and '[توقف امن / خطا]' not in lines else 2

if __name__ == '__main__':
    raise SystemExit(main())
