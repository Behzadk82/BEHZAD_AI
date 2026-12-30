#!/usr/bin/env python3
"""Generate final HTML dashboard for Stage 19 signals — self-contained"""
import sqlite3, json, sys
from pathlib import Path
from datetime import datetime

DB = "/storage/emulated/0/Download/BEHZAD_AI/database/behzad_ai.sqlite3"
JADIR = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage19/dashboards")
OUT = Path("/storage/emulated/0/Download/BEHZAD_AI/reports/stage19/FINAL_DASHBOARD.html")

def P(s=""): print(s, flush=True)

def main():
    P("Loading JSON data...")
    files = {
        "all": JADIR / "05_all_ranked.json",
        "strong_buy": JADIR / "02_strong_buy.json",
        "buy": JADIR / "03_buy.json",
        "sell": JADIR / "04_sell.json",
        "top50": JADIR / "01_top50_buy.json",
    }
    data = {}
    for k, p in files.items():
        if p.exists():
            data[k] = json.loads(p.read_text(encoding="utf-8"))
            P("  " + k + ": " + str(len(data[k])))
        else:
            data[k] = []
            P("  " + k + ": MISSING")
    
    if not data["all"]:
        P("FATAL: no data"); return 1
    
    # Industry map
    P("\nLoading industry map...")
    con = sqlite3.connect(DB, timeout=60)
    ind_map = {}
    for r in con.execute("SELECT symbol, sector_name FROM instruments WHERE symbol IS NOT NULL AND sector_name IS NOT NULL"):
        ind_map[r[0]] = r[1]
    con.close()
    P("  " + str(len(ind_map)) + " industries mapped")
    
    # Stats
    all_data = data["all"]
    stats = {"total": len(all_data)}
    for action in ["STRONG_BUY","BUY","HOLD","SELL","STRONG_SELL"]:
        stats[action] = sum(1 for x in all_data if x.get("action") == action)
    
    # Industry distribution in top 50
    top50_ind = {}
    for x in all_data[:50]:
        ind = ind_map.get(x.get("symbol",""), "—")
        top50_ind[ind] = top50_ind.get(ind, 0) + 1
    top_industries = sorted(top50_ind.items(), key=lambda kv: -kv[1])[:10]
    
    # Timestamp
    ts_disp = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # Build HTML
    P("\nGenerating HTML...")
    
    html_head = """<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BEHZAD AI — Final Signals</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#061622;--card:#0d2233;--line:#24465a;--text:#edf7fb;--muted:#a9c0cc;--gold:#e6bd62;--cyan:#6ed9df;--green:#4ade80;--red:#f87171;--orange:#fb923c;--blue:#60a5fa;--purple:#c084fc}
body{background:linear-gradient(180deg,#061622 0%,#082233 100%);color:var(--text);font-family:Tahoma,Vazir,Arial,sans-serif;min-height:100vh;padding:16px;font-size:13px}
.wrap{max-width:1600px;margin:0 auto}
header{display:flex;align-items:center;gap:12px;padding:14px 18px;background:var(--card);border:1px solid var(--line);border-radius:14px;margin-bottom:14px;flex-wrap:wrap}
.logo{width:42px;height:42px;display:grid;place-items:center;border:1px solid var(--gold);border-radius:12px;color:var(--gold);font-size:20px;font-weight:bold}
h1{font-size:16px;letter-spacing:1px}
.subtitle{color:var(--muted);font-size:11px}
.ts{margin-right:auto;color:var(--muted);font-size:11px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:14px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;border-left:4px solid var(--line)}
.stat.strong-buy{border-left-color:var(--green);background:linear-gradient(90deg,rgba(74,222,128,.15) 0%,var(--card) 100%)}
.stat.buy{border-left-color:var(--cyan)}
.stat.hold{border-left-color:var(--muted)}
.stat.sell{border-left-color:var(--red)}
.stat.total{border-left-color:var(--gold)}
.stat .num{font-size:26px;font-weight:bold;margin-bottom:2px}
.stat .lbl{color:var(--muted);font-size:11px}
.stat.strong-buy .num{color:var(--green)}
.stat.buy .num{color:var(--cyan)}
.stat.sell .num{color:var(--red)}
.stat.total .num{color:var(--gold)}
.controls{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin-bottom:14px;display:flex;flex-direction:column;gap:10px}
.search-row{display:flex;gap:10px;flex-wrap:wrap}
input[type=text]{flex:1;min-width:200px;background:#071a27;color:var(--text);border:1px solid var(--line);border-radius:10px;padding:10px 14px;font-family:inherit;font-size:13px}
input[type=text]:focus{outline:none;border-color:var(--cyan)}
.tabs{display:flex;gap:6px;flex-wrap:wrap}
.tab{padding:7px 14px;background:transparent;border:1px solid var(--line);border-radius:8px;color:var(--muted);cursor:pointer;font-family:inherit;font-size:12px;transition:all .15s}
.tab:hover{border-color:var(--gold)}
.tab.active{background:var(--gold);color:#0a1b28;border-color:var(--gold);font-weight:bold}
.tab[data-action=STRONG_BUY].active{background:var(--green);border-color:var(--green);color:#0a1b28}
.tab[data-action=SELL].active{background:var(--red);border-color:var(--red);color:#fff}
.tabs-count{color:var(--muted);font-size:11px;margin-right:6px}
.tbl-wrap{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:right;padding:10px 10px;color:var(--muted);font-size:11px;font-weight:normal;border-bottom:1px solid var(--line);background:#0a1b28;cursor:pointer;user-select:none;white-space:nowrap;position:sticky;top:0;z-index:2}
th:hover{color:var(--gold)}
th .arrow{opacity:.4;margin-right:3px;font-size:10px}
th.sorted .arrow{opacity:1;color:var(--gold)}
td{padding:8px 10px;border-bottom:1px solid rgba(36,70,90,.3);text-align:right;white-space:nowrap}
tr:last-child td{border-bottom:none}
tbody tr:hover{background:rgba(230,189,98,.05)}
tbody tr{cursor:pointer}
.rank{color:var(--muted);font-weight:bold;direction:ltr}
.symbol{font-weight:bold;font-size:13px}
.score{font-weight:bold;direction:ltr;display:inline-block;padding:3px 10px;border-radius:6px;min-width:50px;text-align:center}
.s-hi{background:rgba(74,222,128,.18);color:var(--green)}
.s-md{background:rgba(96,165,250,.15);color:var(--blue)}
.s-lo{background:rgba(251,146,60,.15);color:var(--orange)}
.s-bad{background:rgba(248,113,113,.18);color:var(--red)}
.s-n{background:rgba(169,192,204,.1);color:var(--muted)}
.comp{display:inline-flex;align-items:center;gap:4px}
.comp-bar{width:36px;height:5px;background:#0a1b28;border-radius:3px;overflow:hidden;border:1px solid var(--line)}
.comp-bar>span{display:block;height:100%;background:var(--cyan)}
.comp-val{direction:ltr;display:inline-block;min-width:26px;font-size:11px;color:var(--muted)}
.comp-val.hi{color:var(--green)}
.comp-val.lo{color:var(--red)}
.badge{padding:2px 8px;border-radius:6px;font-size:10px;font-weight:bold}
.b-high{background:rgba(74,222,128,.18);color:var(--green)}
.b-med{background:rgba(96,165,250,.15);color:var(--blue)}
.b-low{background:rgba(169,192,204,.12);color:var(--muted)}
.action{padding:3px 8px;border-radius:6px;font-size:10px;font-weight:bold}
.a-strong-buy{background:var(--green);color:#0a1b28}
.a-buy{background:rgba(110,217,223,.25);color:var(--cyan)}
.a-hold{background:rgba(169,192,204,.15);color:var(--muted)}
.a-sell{background:rgba(251,146,60,.25);color:var(--orange)}
.a-strong-sell{background:var(--red);color:#fff}
.industry{font-size:11px;color:var(--muted);max-width:150px;overflow:hidden;text-overflow:ellipsis;display:inline-block}
.price{direction:ltr;display:inline-block;color:var(--text);font-weight:bold}
.reasons{font-size:10px;color:var(--muted);margin-top:3px;font-weight:normal}
footer{text-align:center;color:var(--muted);font-size:11px;padding:20px 0}
.empty{text-align:center;padding:40px;color:var(--muted)}
@media(max-width:1100px){.tbl-wrap{overflow-x:auto}table{min-width:1200px}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div class="logo">B</div>
  <div>
    <h1>BEHZAD AI — سیگنال نهایی</h1>
    <div class="subtitle">ترکیب ML + ARIMA + ریسک + صنعت + احساسات</div>
  </div>
  <div class="ts">به‌روزرسانی: """ + ts_disp + """</div>
</header>
<div class="stats">
  <div class="stat total"><div class="num">""" + str(stats["total"]) + """</div><div class="lbl">کل سهم‌ها</div></div>
  <div class="stat strong-buy"><div class="num">""" + str(stats["STRONG_BUY"]) + """</div><div class="lbl">STRONG BUY</div></div>
  <div class="stat buy"><div class="num">""" + str(stats["BUY"]) + """</div><div class="lbl">BUY</div></div>
  <div class="stat hold"><div class="num">""" + str(stats["HOLD"]) + """</div><div class="lbl">HOLD</div></div>
  <div class="stat sell"><div class="num">""" + str(stats["SELL"] + stats["STRONG_SELL"]) + """</div><div class="lbl">SELL + STRONG SELL</div></div>
</div>
<div class="controls">
  <div class="search-row">
    <input type="text" id="search" placeholder="جست‌وجوی نماد یا نام صنعت...">
  </div>
  <div class="tabs" id="tabs">
    <button class="tab active" data-action="all">همه <span class="tabs-count">(""" + str(stats["total"]) + """)</span></button>
    <button class="tab" data-action="STRONG_BUY">STRONG BUY <span class="tabs-count">(""" + str(stats["STRONG_BUY"]) + """)</span></button>
    <button class="tab" data-action="BUY">BUY <span class="tabs-count">(""" + str(stats["BUY"]) + """)</span></button>
    <button class="tab" data-action="HOLD">HOLD <span class="tabs-count">(""" + str(stats["HOLD"]) + """)</span></button>
    <button class="tab" data-action="SELL">SELL <span class="tabs-count">(""" + str(stats["SELL"]) + """)</span></button>
  </div>
</div>
<div class="tbl-wrap">
<table>
<thead>
<tr>
  <th data-sort="rank">رتبه <span class="arrow">↕</span></th>
  <th data-sort="symbol">نماد <span class="arrow">↕</span></th>
  <th>صنعت</th>
  <th data-sort="final_score">امتیاز کل <span class="arrow">↕</span></th>
  <th>سیگنال</th>
  <th data-sort="ml_score">ML <span class="arrow">↕</span></th>
  <th data-sort="arima_score">ARIMA <span class="arrow">↕</span></th>
  <th data-sort="risk_score">ریسک <span class="arrow">↕</span></th>
  <th data-sort="industry_score">صنعت‌امتیاز <span class="arrow">↕</span></th>
  <th data-sort="sentiment_score">احساسات <span class="arrow">↕</span></th>
  <th>اطمینان</th>
  <th data-sort="close_price">قیمت <span class="arrow">↕</span></th>
</tr>
</thead>
<tbody id="tbody"></tbody>
</table>
</div>
<footer>BEHZAD AI — داده واقعی بازار سرمایه ایران — """ + ts_disp + """</footer>
</div>
<script>
const DATA = """ + json.dumps(all_data, ensure_ascii=False) + """;
const INDUSTRY_MAP = """ + json.dumps(ind_map, ensure_ascii=False) + """;

let sortKey = 'final_score';
let sortDir = 'desc';
let filterAction = 'all';
let searchText = '';

function fmtNum(n){if(n==null||!isFinite(n))return'—';n=Number(n);if(Math.abs(n)>=1e9)return(n/1e9).toFixed(2)+'B';if(Math.abs(n)>=1e6)return(n/1e6).toFixed(2)+'M';if(Math.abs(n)>=1e3)return n.toLocaleString('en-US');return n.toFixed(2)}
function scoreClass(v){if(v>=70)return's-hi';if(v>=55)return's-md';if(v>=40)return's-n';if(v>=25)return's-lo';return's-bad'}
function compHtml(v){const pct=Math.max(0,Math.min(100,v||0));const cls=v>=70?'hi':(v<30?'lo':'');return`<span class="comp"><span class="comp-bar"><span style="width:${pct}%"></span></span><span class="comp-val ${cls}">${(v||0).toFixed(0)}</span></span>`}
function actionClass(a){return{a:'a-hold',STRONG_BUY:'a-strong-buy',BUY:'a-buy',HOLD:'a-hold',SELL:'a-sell',STRONG_SELL:'a-strong-sell'}[a]||'a-hold'}
function actionLabel(a){return{a:STRONG_BUY:'STRONG BUY',STRONG_BUY:'STRONG BUY',BUY:'BUY',HOLD:'HOLD',SELL:'SELL',STRONG_SELL:'STRONG SELL'}[a]||a}
function confClass(c){return c==='high'?'b-high':(c==='medium'?'b-med':'b-low')}
function confLabel(c){return{high:'بالا',medium:'متوسط',low:'پایین'}[c]||c}

function applyFilter(){
  let rows = DATA.slice();
  if(filterAction!=='all') rows = rows.filter(r=>r.action===filterAction);
  if(searchText){
    const q = searchText.toLowerCase();
    rows = rows.filter(r=>{
      const sym = (r.symbol||'').toLowerCase();
      const ind = (INDUSTRY_MAP[r.symbol]||'').toLowerCase();
      return sym.includes(q)||ind.includes(q);
    });
  }
  rows.sort((a,b)=>{
    let va=a[sortKey],vb=b[sortKey];
    if(sortKey==='symbol'){va=va||'';vb=vb||'';return sortDir==='asc'?va.localeCompare(vb):vb.localeCompare(va)}
    va=Number(va)||0;vb=Number(vb)||0;
    return sortDir==='asc'?va-vb:vb-va;
  });
  return rows;
}

function render(){
  const rows = applyFilter();
  const tbody = document.getElementById('tbody');
  if(!rows.length){tbody.innerHTML='<tr><td colspan="12" class="empty">نتیجه‌ای یافت نشد</td></tr>';return}
  tbody.innerHTML = rows.slice(0,500).map(r=>{
    const ind = INDUSTRY_MAP[r.symbol]||'—';
    const fs = Number(r.final_score)||0;
    const scoreCls = scoreClass(fs);
    const reasons = (()=>{try{return JSON.parse(r.reasons_json||'[]').join(' · ')}catch(e){return''}})();
    return `<tr>
      <td class="rank">${r.rank||''}</td>
      <td class="symbol">${r.symbol||''}${reasons?'<div class="reasons">'+reasons+'</div>':''}</td>
      <td><span class="industry" title="${ind}">${ind}</span></td>
      <td><span class="score ${scoreCls}">${fs.toFixed(1)}</span></td>
      <td><span class="action ${actionClass(r.action)}">${actionLabel(r.action)}</span></td>
      <td>${compHtml(r.ml_score)}</td>
      <td>${compHtml(r.arima_score)}</td>
      <td>${compHtml(r.risk_score)}</td>
      <td>${compHtml(r.industry_score)}</td>
      <td>${compHtml(r.sentiment_score)}</td>
      <td><span class="badge ${confClass(r.confidence)}">${confLabel(r.confidence)}</span></td>
      <td><span class="price">${fmtNum(r.close_price)}</span></td>
    </tr>`;
  }).join('');
  document.querySelectorAll('th[data-sort]').forEach(th=>{
    th.classList.toggle('sorted',th.dataset.sort===sortKey);
    const arrow = th.querySelector('.arrow');
    if(arrow) arrow.textContent = th.dataset.sort===sortKey ? (sortDir==='asc'?'↑':'↓') : '↕';
  });
}

document.querySelectorAll('#tabs .tab').forEach(b=>{
  b.addEventListener('click',()=>{
    document.querySelectorAll('#tabs .tab').forEach(x=>x.classList.remove('active'));
    b.classList.add('active');
    filterAction = b.dataset.action;
    render();
  });
});
document.querySelectorAll('th[data-sort]').forEach(th=>{
  th.addEventListener('click',()=>{
    const k = th.dataset.sort;
    if(sortKey===k) sortDir = sortDir==='asc'?'desc':'asc';
    else {sortKey=k;sortDir='desc'}
    render();
  });
});
document.getElementById('search').addEventListener('input',e=>{
  searchText = e.target.value.trim();
  render();
});

render();
</script>
</body>
</html>"""
    
    OUT.write_text(html_head, encoding="utf-8")
    P("  wrote: " + str(OUT))
    P("  size: " + str(round(OUT.stat().st_size / 1024, 1)) + " KB")
    
    P("\n" + "=" * 60)
    P("DASHBOARD READY")
    P("=" * 60)
    P("  File: " + str(OUT))
    P("  Open in browser: file://" + str(OUT))
    P("  Or: copy to SD card and open with browser")
    P("\n  Features:")
    P("    - 569 signals with 5 component scores")
    P("    - Filter by action (STRONG_BUY/BUY/HOLD/SELL)")
    P("    - Search by symbol or industry")
    P("    - Sort by any column")
    P("    - Color-coded scores")
    P("    - Confidence badges")
    P("\n✅ DONE — Open the HTML file in your browser")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
