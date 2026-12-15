"""Auditable Stage 09 sentiment/NLP baseline. No synthetic source data."""
import hashlib,re,unicodedata
_POS={"افزایش":1,"رشد":1,"مثبت":1,"سود":.8,"سودآوری":1,"بهبود":1,"صعود":1,"موفق":.8,"growth":1,"profit":.8,"positive":1,"upgrade":1,"beat":1,"strong":.8,"bullish":1}
_NEG={"کاهش":-1,"افت":-1,"منفی":-1,"زیان":-1,"رکود":-1,"ضعیف":-.8,"نزول":-1,"بحران":-1.2,"loss":-1,"negative":-1,"downgrade":-1,"miss":-1,"weak":-.8,"bearish":-1}
def normalize_text(s):
 s=unicodedata.normalize('NFKC',str(s or '')).replace('ي','ی').replace('ك','ک').lower(); return re.sub(r'\s+',' ',s).strip()
def tokens(s): return re.findall(r'[^\W_]+',normalize_text(s),re.UNICODE)
def analyze_text(text,positive_lexicon=None,negative_lexicon=None):
 raw=normalize_text(text); pos=dict(_POS); neg=dict(_NEG); pos.update(positive_lexicon or {}); neg.update(negative_lexicon or {})
 ev=[]; vals=[]
 for lex in (pos,neg):
  for term,w in sorted(lex.items(),key=lambda x:len(x[0]),reverse=True):
   n=len(re.findall(re.escape(normalize_text(term)),raw))
   if n: vals.extend([float(w)]*n); ev.append({'term':term,'polarity':'positive' if float(w)>0 else 'negative','count':n})
 score=sum(vals)/max(1,sum(abs(x) for x in vals)); score=max(-1,min(1,score)); conf=min(.65,.25+.4*len(vals)/max(1,len(tokens(raw)))) if vals else 0
 return {'sentiment_score':score,'sentiment_label':'positive' if score>.08 else ('negative' if score<-.08 else 'neutral'),'confidence':conf,'evidence':ev,'method':'auditable_lexicon_baseline_v1','limitations':['lexicon heuristic','not a trading signal','requires labelled domain calibration']}
def financial_entities(text,aliases=None):
 rules={'TICKER':[r'نماد\s+([آ-یA-Za-z0-9_\-]+)',r'\$([A-Za-z0-9_\-]+)'],'CURRENCY':[r'\b(ریال|تومان|USD|EUR|IRR)\b'],'FINANCIAL_METRIC':[r'\b(EPS|DPS|P/E|P/B|EBITDA|ROE|ROA|NAV|FCF)\b'],'EVENT':[r'(افزایش سرمایه|تقسیم سود|مجمع عمومی|توقف نماد|بازگشایی نماد)'],'ORGANIZATION':[r'(شرکت\s+[آ-یA-Za-z0-9‌ ]{2,40})'],'PERSON':[r'(?:مدیرعامل|رئیس هیئت.?مدیره)\s*[:：]?\s*([آ-ی‌ ]{3,40})']}; out=[]
 for typ,patterns in rules.items():
  for pat in patterns:
   for m in re.finditer(pat,str(text),re.I):
    g=m.group(1) if m.lastindex else m.group(0); st=m.start(1) if m.lastindex else m.start(); out.append({'entity_type':typ,'text':g,'start':st,'end':st+len(g),'canonical':(aliases or {}).get(normalize_text(g),normalize_text(g))})
 return sorted(out,key=lambda x:(x['start'],x['end']))
def fingerprint(item):
 s=normalize_text(item.get('title',''))+'|'+normalize_text(item.get('body',item.get('summary','')))[:1200]
 if s=='|': s=normalize_text(item.get('url',''))
 return hashlib.sha256(s.encode()).hexdigest()
def deduplicate_items(items,threshold=.88):
 if not .5<=threshold<=1: raise ValueError('threshold must be .5..1')
 keep=[]; dup=[]; seen=set()
 for it in items:
  fp=fingerprint(it); title=set(tokens(it.get('title','')))
  if fp in seen: dup.append({'item':it,'reason':'exact_fingerprint'}); continue
  match=None
  for j,old in enumerate(keep):
   other=set(tokens(old.get('title',''))); sim=len(title&other)/len(title|other) if title|other else 0
   if title and sim>=threshold: match=j; break
  if match is not None: dup.append({'item':it,'duplicate_of':match,'reason':'title_similarity'}); continue
  seen.add(fp); keep.append(dict(it,fingerprint=fp))
 return {'items':keep,'duplicates':dup}
def source_credibility(primary_source=False,ownership_verified=False,historical_accuracy=None,transparency=None,correction_policy=False,spam_reports=0):
 for x in (historical_accuracy,transparency):
  if x is not None and not 0<=float(x)<=1: raise ValueError('quality inputs must be 0..1')
 score=.15+(.25 if primary_source else 0)+(.15 if ownership_verified else 0)+.2*float(historical_accuracy or 0)+.15*float(transparency or 0)+(.1 if correction_policy else 0)-min(.3,max(0,int(spam_reports))*.03)
 return {'score':round(max(0,min(1,score)),4),'components':{'primary_source':primary_source,'ownership_verified':ownership_verified,'historical_accuracy':historical_accuracy,'transparency':transparency,'correction_policy':correction_policy,'spam_reports':spam_reports},'method':'transparent_weighted_heuristic_v1','warning':'Heuristic quality score, not a truth guarantee.'}
def analyze_transcript(text):
 if not str(text).strip(): raise ValueError('transcript required')
 sections={'prepared_remarks':[],'qa':[]}; mode='prepared_remarks'
 for line in str(text).splitlines():
  if re.search(r'(Q\s*&\s*A|پرسش\s*و\s*پاسخ|سوالات)',line,re.I): mode='qa'; continue
  if line.strip(): sections[mode].append(line.strip())
 out={k:analyze_text(' '.join(v)) for k,v in sections.items() if v}; out.update({'word_count':len(tokens(text)),'method':'section_aware_lexicon_baseline_v1','limitations':['transcript provenance/completeness required','no acoustic inference','no unsupported speaker attribution']}); return out
def calibration_metrics(probabilities,outcomes,bins=10):
 if len(probabilities)!=len(outcomes) or not probabilities or bins<2: raise ValueError('equal nonempty arrays and bins>=2 required')
 ps=list(map(float,probabilities)); ys=list(map(int,outcomes))
 if any(not 0<=x<=1 for x in ps) or any(y not in (0,1) for y in ys): raise ValueError('invalid probability/outcome')
 brier=sum((p-y)**2 for p,y in zip(ps,ys))/len(ps); ece=0.; rows=[]
 for b in range(bins):
  ix=[i for i,p in enumerate(ps) if b/bins<=p< (b+1)/bins or (b==bins-1 and p==1)]
  if ix:
   c=sum(ps[i] for i in ix)/len(ix); a=sum(ys[i] for i in ix)/len(ix); ece+=len(ix)/len(ps)*abs(c-a); rows.append({'bin':b,'count':len(ix),'mean_confidence':c,'empirical_rate':a})
 return {'brier_score':brier,'expected_calibration_error':ece,'bins':rows,'sample_count':len(ps),'calibration_status':'measured_on_labelled_data'}
