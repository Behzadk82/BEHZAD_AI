#!/usr/bin/env python3
"""
STAGE 09 — MARKET SENTIMENT + BEHAVIORAL COMPLETE
==================================================
- Persian NLP: normalize, tokenize, lexicon-based sentiment
- News sentiment analysis (positive/negative/neutral)
- Symbol extraction (word-boundary regex)
- Daily sentiment index per symbol + market-wide
- Behavioral signals: panic, euphoria, divergence
- Storage: market_sentiment_items, market_sentiment_observations, behavioral_evidence
- JSON export for dashboard
"""

import sqlite3, re, json, time, sys
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import defaultdict

DB_PATH = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
ROOT = Path("/storage/emulated/0/Download/BEHZAD_AI")
OUT = ROOT / "reports" / "stage09"
OUT.mkdir(parents=True, exist_ok=True)
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

def P(s=""): print(s, flush=True)


# ════ Persian NLP ════
PERSIAN_MAP = str.maketrans({
    "ي": "ی", "ك": "ک", "ة": "ه", "أ": "ا", "إ": "ا", "آ": "ا",
    "ؤ": "و", "ئ": "ی",
    "۰":"0","۱":"1","۲":"2","۳":"3","۴":"4","۵":"5","۶":"6","۷":"7","۸":"8","۹":"9",
    "٠":"0","١":"1","٢":"2","٣":"3","٤":"4","٥":"5","٦":"6","٧":"7","٨":"8","٩":"9",
    "\u200c": " ",
})

STOP_WORDS = set("و در به از که این را با است برای تا یا هم همه نه بی بر یک خود می شده بود باشد آن او ما شما من اگر اما ولی پس زیرا چون درصد هزار میلیون میلیارد تریلیون ریال تومان بین طی طبق بنابراین همچنین ضمن درباره مورد سپس بعد قبل پیش".split())

POS = {
    "رشد":0.8,"افزایش":0.7,"صعود":0.8,"سود":0.9,"سودآوری":0.9,"بهبود":0.7,
    "پیشرفت":0.7,"تقویت":0.7,"موفق":0.8,"موفقیت":0.8,"برتری":0.6,"خرید":0.6,
    "درآمد":0.6,"بازدهی":0.7,"رونق":0.8,"جهش":0.9,"توسعه":0.6,"سرمایه":0.5,
    "تصویب":0.5,"موافقت":0.5,"پذیرش":0.6,"برنده":0.7,"مناقصه":0.6,"قرارداد":0.6,
    "صعودی":0.8,"حمایت":0.5,"رکورد":0.7,"گسترش":0.6,"قدرت":0.5,"تقاضا":0.4,
    "امیدوار":0.5,"خوشبین":0.7,"مطلوب":0.6,"مناسب":0.5,"توزیع":0.5,
}
NEG = {
    "کاهش":0.7,"افت":0.8,"ضرر":0.9,"زیان":0.9,"بحران":0.9,"ریزش":0.9,
    "سقوط":0.9,"نزول":0.8,"ضعیف":0.7,"نامناسب":0.6,"توقف":0.6,"تعلیق":0.7,
    "بازداشت":0.8,"مشکل":0.7,"چالش":0.6,"ریسک":0.5,"شکست":0.8,"رکود":0.8,
    "تنش":0.7,"تخلف":0.8,"جریمه":0.7,"لغو":0.7,"رد":0.6,"مخالفت":0.6,
    "نزولی":0.8,"فروش":0.5,"عرضه":0.4,"تخریب":0.7,"نگرانی":0.6,"بدبین":0.7,
    "منفی":0.7,"بدهی":0.6,
}
NEGATORS = {"نه","نیست","نبود","بدون","بی","غیر","عدم","نمی"}


def normalize(text):
    if not text: return ""
    t = str(text).translate(PERSIAN_MAP)
    t = re.sub(r"[^\u0600-\u06FF0-9\s.%+-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def tokenize(text):
    return [tok for tok in normalize(text).split(" ") if tok and len(tok) >= 2 and tok not in STOP_WORDS]


def analyze_sentiment(text):
    tokens = tokenize(text)
    if not tokens:
        return 0.0, "neutral", [], []
    pos_hits = []
    neg_hits = []
    negated_until = -1
    for i, tok in enumerate(tokens):
        if tok in NEGATORS:
            negated_until = i + 2
            continue
        neg_after = (i + 1 < len(tokens)) and (tokens[i + 1] in NEGATORS)
        is_neg = (i <= negated_until) or neg_after
        if tok in POS:
            w = POS[tok]
            if is_neg: neg_hits.append((tok, w))
            else: pos_hits.append((tok, w))
        elif tok in NEG:
            w = NEG[tok]
            if is_neg: pos_hits.append((tok, w))
            else: neg_hits.append((tok, w))
    ps = sum(w for _, w in pos_hits)
    ns = sum(w for _, w in neg_hits)
    tot = ps + ns
    if tot < 0.5:
        return 0.0, "neutral", pos_hits, neg_hits
    score = (ps - ns) / tot
    if score >= 0.2: label = "positive"
    elif score <= -0.2: label = "negative"
    else: label = "neutral"
    return round(score, 4), label, pos_hits, neg_hits


def safe_table(cur, name, cols_spec):
    """Ensure table exists. Rebuild if empty, adapt if has data."""
    existing = [c[1] for c in cur.execute("PRAGMA table_info(" + name + ")").fetchall()]
    if not existing:
        cols_sql = ", ".join(c + " " + t for c, t in cols_spec)
        cur.execute("CREATE TABLE " + name + " (" + cols_sql + ")")
        return [c for c, _ in cols_spec], "created"
    n = cur.execute("SELECT COUNT(*) FROM " + name).fetchone()[0]
    if n == 0:
        cur.execute("DROP TABLE " + name)
        cols_sql = ", ".join(c + " " + t for c, t in cols_spec)
        cur.execute("CREATE TABLE " + name + " (" + cols_sql + ")")
        return [c for c, _ in cols_spec], "recreated"
    return existing, "kept_" + str(n)


def insert_adapting(cur, table, rows_dicts, cols):
    """Insert dicts into table using only columns that exist."""
    if not rows_dicts or not cols:
        return 0, 0
    ins_cols = [c for c in cols if c in rows_dicts[0]]
    if not ins_cols:
        return 0, len(rows_dicts)
    cn = ",".join(ins_cols)
    ph = ",".join(["?"] * len(ins_cols))
    sql = "INSERT INTO " + table + " (" + cn + ") VALUES (" + ph + ")"
    count = 0
    failed = 0
    for r in rows_dicts:
        try:
            cur.execute(sql, [r.get(c) for c in ins_cols])
            if cur.rowcount > 0: count += 1
        except Exception:
            failed += 1
    return count, failed


def main():
    t0 = time.time()
    P("=" * 60)
    P("STAGE 09 — MARKET SENTIMENT + BEHAVIORAL")
    P("Started: " + TS)
    P("=" * 60)

    con = sqlite3.connect(DB_PATH, timeout=120)
    con.execute("PRAGMA journal_mode=WAL")
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # ═══ 1. Check tables
    P("\n【1】 Check tables")
    for t in ["news_items","instruments","market_history_records",
              "market_sentiment_items","market_sentiment_observations","behavioral_evidence"]:
        e = cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
        if e:
            n = cur.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
            cols = [c[1] for c in cur.execute("PRAGMA table_info(" + t + ")").fetchall()]
            P("  " + t.ljust(35) + " YES " + str(n).rjust(6) + " rows, " + str(len(cols)) + " cols")
        else:
            P("  " + t.ljust(35) + " NO")

    # ═══ 2. Ensure tables
    P("\n【2】 Ensure Stage 09 tables")
    items_cols_spec = [
        ("item_id","INTEGER PRIMARY KEY AUTOINCREMENT"),
        ("news_id","INTEGER"),("title","TEXT"),("source","TEXT"),
        ("news_date","TEXT"),("sentiment_score","REAL"),
        ("sentiment_label","TEXT"),("pos_hits","INTEGER"),
        ("neg_hits","INTEGER"),("pos_words","TEXT"),
        ("neg_words","TEXT"),("symbols_found","TEXT"),
        ("processed_at","TEXT"),
    ]
    items_cols, status = safe_table(cur, "market_sentiment_items", items_cols_spec)
    P("  market_sentiment_items: " + status + " (" + str(len(items_cols)) + " cols)")

    obs_cols_spec = [
        ("obs_id","INTEGER PRIMARY KEY AUTOINCREMENT"),
        ("entity_id","TEXT"),("entity_type","TEXT"),("obs_date","TEXT"),
        ("avg_sentiment","REAL"),("news_count","INTEGER"),
        ("positive_count","INTEGER"),("negative_count","INTEGER"),
        ("neutral_count","INTEGER"),("sentiment_index","REAL"),
        ("calculated_at","TEXT"),
    ]
    obs_cols, status = safe_table(cur, "market_sentiment_observations", obs_cols_spec)
    P("  market_sentiment_observations: " + status + " (" + str(len(obs_cols)) + " cols)")

    beh_cols_spec = [
        ("evidence_id","INTEGER PRIMARY KEY AUTOINCREMENT"),
        ("symbol","TEXT"),("instrument_id","TEXT"),("signal_date","TEXT"),
        ("signal_type","TEXT"),("strength","REAL"),
        ("details_json","TEXT"),("detected_at","TEXT"),
    ]
    beh_cols, status = safe_table(cur, "behavioral_evidence", beh_cols_spec)
    P("  behavioral_evidence: " + status + " (" + str(len(beh_cols)) + " cols)")
    con.commit()

    # ═══ 3. Symbols
    P("\n【3】 Symbols")
    symbols = [r[0] for r in cur.execute("SELECT symbol FROM instruments WHERE symbol IS NOT NULL").fetchall() if r[0] and len(r[0]) >= 3]
    P("  " + str(len(symbols)) + " symbols")

    symbol_patterns = []
    for s in symbols:
        try:
            pat = re.compile(r"(?:^|\s)" + re.escape(s) + r"(?:\s|$|[،.,!?؟:;()\[\]])")
            symbol_patterns.append((s, pat))
        except Exception:
            pass
    P("  " + str(len(symbol_patterns)) + " regex compiled")

    # ═══ 4. Load news
    P("\n【4】 Load news_items")
    news = cur.execute("SELECT news_id, title, source, published_at FROM news_items ORDER BY news_id").fetchall()
    P("  " + str(len(news)) + " news")
    if not news:
        P("FATAL: no news")
        con.close()
        return 1

    # ═══ 5. Process
    P("\n【5】 Sentiment + entity extraction")
    items_out = []
    label_counts = {"positive":0,"negative":0,"neutral":0}

    for r in news:
        nid = r["news_id"]
        title = r["title"] or ""
        source = r["source"] or ""
        published = r["published_at"] or ""

        nd = ""
        if published:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", published)
            if m: nd = m.group(1)
        if not nd: nd = TS[:8]

        score, label, ph, nh = analyze_sentiment(title)
        label_counts[label] += 1

        nt = normalize(title)
        found = []
        for sym, pat in symbol_patterns:
            if pat.search(nt):
                found.append(sym)
                if len(found) >= 5: break

        # fallback: use symbol_hint if regex found nothing
        if not found:
            hint_row = cur.execute("SELECT symbol_hint FROM news_items WHERE news_id = ?", (nid,)).fetchone()
            if hint_row and hint_row["symbol_hint"]:
                found = [hint_row["symbol_hint"]]

        items_out.append({
            "news_id": nid, "title": title[:500], "source": source[:50],
            "news_date": nd, "sentiment_score": score, "sentiment_label": label,
            "pos_hits": len(ph), "neg_hits": len(nh),
            "pos_words": ",".join(w for w, _ in ph[:10]),
            "neg_words": ",".join(w for w, _ in nh[:10]),
            "symbols_found": ",".join(found),
            "processed_at": datetime.now().isoformat(),
        })

    P("  labels: positive=" + str(label_counts["positive"]) + " negative=" + str(label_counts["negative"]) + " neutral=" + str(label_counts["neutral"]))
    n_with_sym = sum(1 for x in items_out if x["symbols_found"])
    P("  items with symbol: " + str(n_with_sym) + "/" + str(len(items_out)))

    # ═══ 6. Insert items
    P("\n【6】 Insert sentiment items")
    cur.execute("DELETE FROM market_sentiment_items")
    n_ins, n_fail = insert_adapting(cur, "market_sentiment_items", items_out, items_cols)
    con.commit()
    P("  inserted: " + str(n_ins) + " (failed: " + str(n_fail) + ")")

    # samples
    P("\n  sample sentiment items:")
    for r in cur.execute("SELECT news_id, sentiment_label, sentiment_score, title FROM market_sentiment_items WHERE sentiment_label != 'neutral' LIMIT 5"):
        P("    " + str(r["sentiment_label"]).ljust(10) + " " + format(r["sentiment_score"], "+.3f") + "  " + str(r["title"])[:60])

    # ═══ 7. Aggregate
    P("\n【7】 Aggregate per (symbol, date)")
    per_sym_date = defaultdict(lambda: {"scores":[],"labels":[]})
    for r in cur.execute("SELECT news_date, sentiment_score, sentiment_label, symbols_found FROM market_sentiment_items WHERE symbols_found != ''"):
        d = r["news_date"] or TS[:8]
        for sym in (r["symbols_found"] or "").split(","):
            sym = sym.strip()
            if not sym: continue
            per_sym_date[(sym, d)]["scores"].append(r["sentiment_score"])
            per_sym_date[(sym, d)]["labels"].append(r["sentiment_label"])
    P("  (symbol, date) pairs: " + str(len(per_sym_date)))

    by_date = defaultdict(lambda: {"scores":[],"labels":[]})
    for r in cur.execute("SELECT news_date, sentiment_score, sentiment_label FROM market_sentiment_items"):
        d = r["news_date"] or TS[:8]
        by_date[d]["scores"].append(r["sentiment_score"])
        by_date[d]["labels"].append(r["sentiment_label"])
    P("  market dates: " + str(len(by_date)))

    # ═══ 8. Observations
    P("\n【8】 Build observations")
    obs_out = []
    ts_now = datetime.now().isoformat()

    for (sym, d), data in per_sym_date.items():
        scores = data["scores"]; labels = data["labels"]
        avg = sum(scores)/len(scores) if scores else 0
        obs_out.append({
            "entity_id": sym, "entity_type": "symbol", "obs_date": d,
            "avg_sentiment": round(avg, 4), "news_count": len(scores),
            "positive_count": sum(1 for x in labels if x == "positive"),
            "negative_count": sum(1 for x in labels if x == "negative"),
            "neutral_count": sum(1 for x in labels if x == "neutral"),
            "sentiment_index": round(avg * 100, 2),
            "calculated_at": ts_now,
        })

    for d, data in by_date.items():
        scores = data["scores"]; labels = data["labels"]
        avg = sum(scores)/len(scores) if scores else 0
        obs_out.append({
            "entity_id": "MARKET", "entity_type": "market", "obs_date": d,
            "avg_sentiment": round(avg, 4), "news_count": len(scores),
            "positive_count": sum(1 for x in labels if x == "positive"),
            "negative_count": sum(1 for x in labels if x == "negative"),
            "neutral_count": sum(1 for x in labels if x == "neutral"),
            "sentiment_index": round(avg * 100, 2),
            "calculated_at": ts_now,
        })

    cur.execute("DELETE FROM market_sentiment_observations")
    n_ins, n_fail = insert_adapting(cur, "market_sentiment_observations", obs_out, obs_cols)
    con.commit()
    P("  inserted: " + str(n_ins) + " (failed: " + str(n_fail) + ")")

    # ═══ 9. Behavioral
    P("\n【9】 Behavioral signals")
    beh_out = []
    sym_data = defaultdict(list)
    for r in cur.execute("SELECT entity_id, obs_date, avg_sentiment, sentiment_index FROM market_sentiment_observations WHERE entity_type='symbol' ORDER BY entity_id, obs_date"):
        sym_data[r["entity_id"]].append((r["obs_date"], r["avg_sentiment"], r["sentiment_index"]))

    P("  symbols with sentiment: " + str(len(sym_data)))

    for sym, series in sym_data.items():
        if not series: continue
        latest_date, latest_score, latest_idx = series[-1]
        try:
            hist = cur.execute("SELECT close_price, volume FROM market_history_records WHERE symbol = ? AND volume > 0 ORDER BY source_date_raw DESC LIMIT 10", (sym,)).fetchall()
            if len(hist) < 5: continue
            c_last = float(hist[0]["close_price"] or 0)
            c_5ago = float(hist[min(5, len(hist)-1)]["close_price"] or 0)
            if c_5ago <= 0: continue
            ret_5d = (c_last - c_5ago) / c_5ago * 100
            v_recent = float(np.mean([h["volume"] or 0 for h in hist[:3]]))
            v_older = float(np.mean([h["volume"] or 0 for h in hist[3:]]))
            v_surge = (v_recent / v_older) if v_older > 0 else 1.0

            if latest_score < -0.3 and ret_5d < -5 and v_surge > 1.5:
                beh_out.append({"symbol": sym, "instrument_id": None, "signal_date": latest_date,
                               "signal_type": "panic",
                               "strength": round(min(1.0, abs(latest_score)*2 + v_surge*0.3), 3),
                               "details_json": json.dumps({"score": latest_score, "ret_5d": round(ret_5d,2), "vol_surge": round(v_surge,2)}),
                               "detected_at": ts_now})
            if latest_score > 0.3 and ret_5d > 5 and v_surge > 1.5:
                beh_out.append({"symbol": sym, "instrument_id": None, "signal_date": latest_date,
                               "signal_type": "euphoria",
                               "strength": round(min(1.0, latest_score*2 + v_surge*0.3), 3),
                               "details_json": json.dumps({"score": latest_score, "ret_5d": round(ret_5d,2), "vol_surge": round(v_surge,2)}),
                               "detected_at": ts_now})
            if (latest_score > 0.3 and ret_5d < -3) or (latest_score < -0.3 and ret_5d > 3):
                beh_out.append({"symbol": sym, "instrument_id": None, "signal_date": latest_date,
                               "signal_type": "divergence", "strength": 0.5,
                               "details_json": json.dumps({"score": latest_score, "ret_5d": round(ret_5d,2)}),
                               "detected_at": ts_now})
        except Exception:
            pass

    P("  signals: " + str(len(beh_out)))
    cur.execute("DELETE FROM behavioral_evidence WHERE signal_type IN ('panic','euphoria','divergence')")
    n_ins, n_fail = insert_adapting(cur, "behavioral_evidence", beh_out, beh_cols)
    con.commit()
    P("  inserted: " + str(n_ins) + " (failed: " + str(n_fail) + ")")

    P("\n  signal distribution:")
    for r in cur.execute("SELECT signal_type, COUNT(*) FROM behavioral_evidence WHERE signal_type IN ('panic','euphoria','divergence') GROUP BY signal_type"):
        P("    " + str(r[0]).ljust(15) + " " + str(r[1]))

    # ═══ 10. Report
    P("\n【10】 Report")

    P("\n  top 10 positive symbols:")
    for r in cur.execute("SELECT entity_id, avg_sentiment, news_count, sentiment_index FROM market_sentiment_observations WHERE entity_type='symbol' AND avg_sentiment > 0.2 ORDER BY avg_sentiment DESC LIMIT 10"):
        P("    " + str(r["entity_id"]).ljust(15) + " score=" + format(r["avg_sentiment"], "+.2f") + "  news=" + str(r["news_count"]) + "  idx=" + format(r["sentiment_index"], "+.1f"))

    P("\n  top 10 negative symbols:")
    for r in cur.execute("SELECT entity_id, avg_sentiment, news_count, sentiment_index FROM market_sentiment_observations WHERE entity_type='symbol' AND avg_sentiment < -0.2 ORDER BY avg_sentiment ASC LIMIT 10"):
        P("    " + str(r["entity_id"]).ljust(15) + " score=" + format(r["avg_sentiment"], "+.2f") + "  news=" + str(r["news_count"]) + "  idx=" + format(r["sentiment_index"], "+.1f"))

    P("\n  market-wide sentiment:")
    for r in cur.execute("SELECT obs_date, avg_sentiment, news_count, positive_count, negative_count, sentiment_index FROM market_sentiment_observations WHERE entity_type='market' ORDER BY obs_date DESC LIMIT 10"):
        P("    " + str(r["obs_date"]) + "  score=" + format(r["avg_sentiment"], "+.3f") + "  news=" + str(r["news_count"]).rjust(3) + "  idx=" + format(r["sentiment_index"], "+.1f"))

    # ═══ 11. Final
    P("\n" + "=" * 60)
    P("FINAL SUMMARY")
    P("=" * 60)

    n_items_total = cur.execute("SELECT COUNT(*) FROM market_sentiment_items").fetchone()[0]
    n_sym_obs = cur.execute("SELECT COUNT(*) FROM market_sentiment_observations WHERE entity_type='symbol'").fetchone()[0]
    n_mkt_obs = cur.execute("SELECT COUNT(*) FROM market_sentiment_observations WHERE entity_type='market'").fetchone()[0]
    n_beh_total = cur.execute("SELECT COUNT(*) FROM behavioral_evidence WHERE signal_type IN ('panic','euphoria','divergence')").fetchone()[0]

    P("  news processed:          " + str(len(items_out)))
    P("  sentiment items:         " + str(n_items_total))
    P("  per-symbol observations: " + str(n_sym_obs))
    P("  market observations:     " + str(n_mkt_obs))
    P("  behavioral signals:      " + str(n_beh_total))
    P("  elapsed:                 " + str(int(time.time()-t0)) + "s")

    # ═══ 12. JSON
    P("\n  export JSON...")
    jdir = OUT / "dashboards"
    jdir.mkdir(exist_ok=True)

    def dump_json(sql, fname):
        try:
            rows = [dict(r) for r in cur.execute(sql).fetchall()]
            (jdir / fname).write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
            return len(rows)
        except Exception as e:
            P("  " + fname + " ERR: " + str(e)[:60])
            return 0

    n1 = dump_json("SELECT * FROM market_sentiment_observations WHERE entity_type='market' ORDER BY obs_date DESC", "01_market_sentiment.json")
    n2 = dump_json("SELECT * FROM market_sentiment_observations WHERE entity_type='symbol' AND avg_sentiment != 0 ORDER BY avg_sentiment DESC LIMIT 50", "02_symbol_sentiment.json")
    n3 = dump_json("SELECT * FROM behavioral_evidence WHERE signal_type IN ('panic','euphoria','divergence') ORDER BY strength DESC LIMIT 50", "03_behavioral_signals.json")
    n4 = dump_json("SELECT * FROM market_sentiment_items WHERE sentiment_label != 'neutral' ORDER BY sentiment_score DESC LIMIT 50", "04_top_news.json")

    P("  JSON: " + str(n1) + " market, " + str(n2) + " symbols, " + str(n3) + " signals, " + str(n4) + " news")

    con.close()
    P("\n✅ STAGE 09 COMPLETE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
