"""Isolated compact-selector experiment. Never writes application files."""
import copy,hashlib,json,statistics,sys,time
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent
nb=ROOT/'rag_chatbot.ipynb'
protected=[p for p in ROOT.iterdir() if p.is_file() and p.suffix in {'.py','.ipynb'}]
before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
n=json.loads(nb.read_text(encoding='utf-8'));g={'__name__':'isolated_experiment'}
for i in range(1,6):exec(compile(''.join(n['cells'][i]['source']),f'unchanged_notebook_cell_{i}','exec'),g)
assert g['OLLAMA_MODEL']=='qwen2.5:3b' and g['OLLAMA_OPTIONS']['num_thread']==6
original=g['generate_local']
# Preserve every baseline selection instruction except the requirement to emit a reason.
def compact(system,user,metrics,stage,schema=None):
 if stage!='selection':return original(system,user,metrics,stage,schema)
 system=system.replace('First explain in one short sentence which facts answer it, then set supported, then select source_ids. ','Set supported and select source_ids. ')
 system+=' Return only the compact JSON object; do not generate an explanation. The selected IDs retain complete original passages for synthesis, verification and citations.'
 schema=copy.deepcopy(schema);schema['properties'].pop('reason');schema['required'].remove('reason')
 result=original(system,user,metrics,stage,schema)
 return result
history=[{'role':'user','content':'Explain Traffic Jam Assist.'}]
cases=[
 ('accelerator','Can Traffic Jam Assist still operate when I press the accelerator pedal?',None,True,[28]),
 ('accelerator_followup','What if I accelerate?',history,True,[28]),
 ('unsupported','Can Traffic Jam Assist automatically pay tolls?',None,False,[]),
 ('unsupported_conditional','Can the Emergency Driving Stop System be canceled if the driver pays tolls?',None,False,[]),
 ('conditional','Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?',None,True,[22]),
 ('lta_restrictions','What are the operating conditions and restrictions of Lane Tracing Assist?',None,True,[14,15]),
 ('lta_overview_control','What does Lane Tracing Assist do?',None,True,[14]),
 ('cancel_followup','When does it cancel?',history,True,[28]),
 ('lane_change','When can Lane Change Assist cancel if the turn signal lever is moved in the opposite direction?',None,True,[20]),
]
# Independent PDF text, not selector-produced evidence. Store all pages for review.
with g['fitz'].open(g['PDF_PATH']) as doc:
 pdf=[{'page':i+1,'text':p.get_text()} for i,p in enumerate(doc)]
(OUT/'pdf_reference.json').write_text(json.dumps(pdf,ensure_ascii=False,indent=2),encoding='utf-8')
rows=[]
meta={'model':g['OLLAMA_MODEL'],'digest':g['MODEL_DIGEST'],'options':g['OLLAMA_OPTIONS'],'pdf_digest':g['PDF_DIGEST'],'protected_before':before,'design':'Two paired passes, reversed variant order; answer/retrieval caches cleared before every call; unchanged synthesis and verification; pure overview retained as selector-bypass control.'}
def save():
 (OUT/'results.json').write_text(json.dumps({'metadata':meta,'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
# Warm model only, no thread sweep.
g['local_http'].post(g['OLLAMA_URL']+'/api/chat',json={'model':g['OLLAMA_MODEL'],'messages':[{'role':'user','content':'Reply OK.'}],'stream':False,'keep_alive':'2h','options':dict(g['OLLAMA_OPTIONS'],num_predict=4)},timeout=90).raise_for_status()
for repeat in range(2):
 for label,q,h,expected,pages in cases:
  for variant in (['baseline','compact'] if repeat==0 else ['compact','baseline']):
   g['clear_answer_cache']();g['retrieval_cache'].clear();g['generate_local']=original if variant=='baseline' else compact
   start=time.perf_counter();result=g['answer_manual'](q,history=h);elapsed=time.perf_counter()-start
   m=copy.deepcopy(g['last_rag_metrics']);query=m.get('resolved_query',q)
   available=g['prepare_evidence'](query,{})
   # Check selected passages against independently extracted PDF, normalizing PDF line wraps.
   def norm(s):return ''.join(c.lower() for c in s if c.isalnum())
   provenance=[]
   for c in result.get('evidence',[]):
    raw=norm(pdf[c['page']-1]['text']);text=norm(c['text'])
    provenance.append({'page':c['page'],'all_60_character_spans_in_pdf':all(text[i:i+60] in raw for i in range(0,max(1,len(text)-59),30))})
   a=result['answer'].lower();selected=' '.join(c['text'] for c in result.get('evidence',[])).lower()
   checks={'expected_support':(result['status']=='verified')==expected,'citation_pages_exist':all(1<=p<=len(pdf) for p in result['pages']),'selected_text_matches_pdf':all(x['all_60_character_spans_in_pdf'] for x in provenance)}
   if not expected:checks['unsupported_has_no_citations']=not result['pages']
   if label.startswith('accelerator'):
    for name,text in [('answer',a),('selected_evidence',selected)]:checks[name+'_threshold']=all(v in text for v in ['6 mph','10 km/h','or more','cancel']);checks[name+'_normal_acceleration']='accelerat' in text
    checks['accelerator_pdf_page']=28 in result['pages']
   if label.startswith('lta'):
    for name,text in [('answer',a),('selected_evidence',selected)]:
     checks[name+'_highway_restriction']=all(v in text for v in ['only','highways','expressways'])
     checks[name+'_cruise_prerequisite']='dynamic radar cruise control' in text
    if label=='lta_restrictions':
     for v in ['10','13','3','4','turn signal','sharp curve','center','stabilizer','hands']:
      checks['operating_condition_'+v]=v in a
   if label=='conditional':checks['brake_condition']='brake' in a and 'cancel' in a
   row={'repeat':repeat+1,'variant':variant,'case':label,'question':q,'history':h,'expected_supported':expected,'reference_pages_hint':pages,'result':result,'metrics':m,'wall_seconds':elapsed,'available_evidence':available,'pdf_provenance':provenance,'checks':checks}
   rows.append(row);save();print(json.dumps({'repeat':repeat+1,'variant':variant,'case':label,'tokens':m.get('selection_output_tokens',0),'selector_seconds':m.get('selection_seconds',0),'total_seconds':elapsed,'status':result['status'],'failed':[k for k,v in checks.items() if not v]},ensure_ascii=False),flush=True)
meta['protected_after']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
meta['application_unchanged']=before==meta['protected_after'];save()
print('COMPLETE application unchanged:',meta['application_unchanged'],flush=True)
