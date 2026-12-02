"""Regression checks; real Ollama calls are labelled and kept separate from mocks."""
import ast,copy,json,re,sys,time
from pathlib import Path
from unittest.mock import patch
sys.stdout.reconfigure(encoding='utf-8')
n=json.loads(Path('rag_chatbot.ipynb').read_text(encoding='utf-8'));g={};checks=[];real=[]
def check(name,value):
 checks.append({'name':name,'passed':bool(value)});print('CHECK',name,bool(value),flush=True)
def save():
 Path('quality_repair_results.json').write_text(json.dumps({'checks':checks,'real_ollama':real,'startup_seconds':startup},ensure_ascii=False,indent=2),encoding='utf-8')
t=time.perf_counter()
for i in range(1,6):exec(compile(''.join(n['cells'][i]['source']),f'cell{i}','exec'),g)
startup=round(time.perf_counter()-t,4)
h=[dict(role='user',content='Explain Traffic Jam Assist.')]
q=g['resolve_question']('What if I accelerate?',h)
check('follow-up resolves context','Traffic Jam Assist' in q)
check('control question not feature overview',not g['is_feature_overview'](q))
check('broad feature query is overview',g['is_feature_overview']('What does Lane Tracing Assist do?'))
ev=g['prepare_evidence']('What does Lane Tracing Assist do?',{})
lta=next((c for c in ev.values() if 'Use this function only on highways and expressways' in c['text']),None)
check('indexed evidence retains adjoining highway restriction',bool(lta) and lta['page']==14)
if lta:
 result=g['validate_synthesis']('Lane Tracing Assist helps the driver stay in the lane.',[lta],{},'What does Lane Tracing Assist do?')
 check('omitted restriction restored from cited PDF evidence','only' in result.lower() and 'highways' in result.lower() and 'expressways' in result.lower())
 check('restriction preserves real PDF provenance',lta['page']==14)
 check('dynamic radar prerequisite remains available', 'dynamic radar cruise control is not operating' in lta['text'].lower())
 check('omitted dynamic radar prerequisite restored', 'dynamic radar cruise control' in result.lower())
# Real source and NLI model: a mistaken cross-bullet claim must not be displayed.
lca=next(c for c in g['retrieval_units'] if c['page']==20 and 'turn signal lever is operated in the opposite direction' in c['text'])
bad='Lane Change Assist will cancel when the turn signal lever is operated in the opposite direction, while steering the wheel to prevent a collision.'
audit={};fixed=g['validate_synthesis'](bad,[lca],audit,'When can Lane Change Assist cancel if the turn signal lever is moved in the opposite direction?')
check('cross-condition hallucination removed','collision' not in fixed.lower() and 'opposite direction' in fixed.lower())
check('possible cancellation does not become unconditional','may' in fixed.lower() and 'will cancel' not in fixed.lower())
fixed_unhedged=g['validate_synthesis']('Lane Change Assist cancels when the turn signal is moved in the opposite direction.',[lca],{},'When can Lane Change Assist cancel if the turn signal is moved in the opposite direction?')
check('unhedged cancellation is not overstated','may' in fixed_unhedged.lower())
monitor=next(c for c in g['retrieval_units'] if c['page']==9 and 'strong impact' in c['text'] and 'dealer' in c['text'])
action=g['validate_synthesis']('A strong impact may cause the driver monitor camera to be misaligned.',[monitor],{},'What should I do after a strong impact to the driver monitor camera?')
check('inspection action not omitted','dealer' in action.lower() and 'inspect' in action.lower())
# The conditional answerability recheck uses existing NLI only and must reject
# changes in condition or unrelated claimed capabilities.
edss_q='Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?'
edss_e=g['prepare_evidence'](edss_q,{})
check('supported conditional recovered from PDF',g['recover_conditional_support'](edss_q,edss_e,{}) is not None)
check('unrelated conditional not recovered',g['recover_conditional_support']('Can the Emergency Driving Stop System be canceled if the driver pays tolls?',edss_e,{}) is None)
check('reversed condition not recovered',g['recover_conditional_support']('Can the Emergency Driving Stop System be canceled if the driver releases the brake pedal?',edss_e,{}) is None)
toll_source=[{'page':26,'text':'The Traffic Jam Assist function is not an automated driving system. Always pay careful attention to surrounding conditions as use of the system is the responsibility of the driver.'}]
toll_answer=g['validate_synthesis']('Traffic Jam Assist can pay tolls automatically.',toll_source,{},'Can Traffic Jam Assist pay tolls?')
check('unrelated evidence does not become a yes/no answer',toll_answer is None)

edss_source=list(edss_e.values())
fixed_universal=g['validate_synthesis']('The Emergency Driving Stop System can be canceled if the driver presses any of the pedals.',edss_source,{},edss_q)
check('unsupported universal pedal claim removed','any of the pedals' not in fixed_universal.lower() and 'brake pedal' in fixed_universal.lower())
# Exercise response orchestration without an LLM. The facts used for the mocks are
# drawn from the real PDF, not application answer constants.
cancel_ev=g['prepare_evidence']('When does Traffic Jam Assist cancel?',{})
cancel_id=next((i for i,c in cancel_ev.items() if 'temporarily canceled' in c['text']),None)
if cancel_id is not None:
 def mock_cancel(system,user,metrics,stage,schema=None):
  return {'supported':True,'source_ids':[cancel_id],'reason':'supported'} if stage=='selection' else 'The function may be temporarily canceled when operating conditions are no longer met.'
 with patch.dict(g,generate_local=mock_cancel):
  r=g['answer_manual']('When does it cancel?',history=h)
 check('partial cancellation answer qualified',r['status']=='verified' and 'some documented conditions' in r['answer'] and 'other conditions may also apply' in r['answer'])
else:check('cancellation evidence retrieval',False)
ui=''.join(n['cells'][6]['source']);backup=max(Path('.').glob('rag_chatbot.backup-*-quality.ipynb'),key=lambda p:p.stat().st_mtime);previous=json.loads(backup.read_text(encoding='utf-8'))
old_ui=''.join(previous['cells'][6]['source'])
check('visual CSS unchanged',re.search(r'premium_css = """(.*?)""',ui,re.S).group(1)==re.search(r'premium_css = """(.*?)""',old_ui,re.S).group(1))
check('UI component layout unchanged',ui[ui.index('with gr.Blocks('):ui.index('    send_event =')]==old_ui[old_ui.index('with gr.Blocks('):old_ui.index('    send_event =')])
check('progress indicators hidden',ui.count('show_progress="hidden"')==2 and "content': 'Searching the PDF manual..." not in ui)
check('pure feature definition recognised',g['is_pure_feature_question'](g['resolve_question']('What is traffic jam?')))
check('unrelated capability not a pure definition',not g['is_pure_feature_question'](g['resolve_question']('What is the toll payment capability of Traffic Jam Assist?')))
feature_evidence=g['prepare_evidence'](g['resolve_question']('What is traffic jam?'),{})
calls=[]
def fake_generation(system,user,metrics,stage,schema=None):
 calls.append(stage)
 if stage=='selection':return {'supported':False,'source_ids':[1],'reason':'not established'}
 return feature_evidence[1]['text']
g['clear_answer_cache']()
with patch.dict(g,generate_local=fake_generation):
 r=g['answer_manual']('What is traffic jam?')
 check('feature overview uses one generation call',r['status']=='verified' and calls==['generation'])
 def forbidden(*a,**k):raise AssertionError('Cache attempted inference')
 with patch.dict(g,generate_local=forbidden,prepare_evidence=forbidden):
  for q in ['What is traffic jam?','What does Traffic Jam Assist do?','Explain TJA','Tell me about Traffic Jam Assist']:
   cached=g['answer_manual'](q)
   check('equivalent feature overview cache '+q,cached['status']=='verified' and g['last_rag_metrics']['cache_hit'])
 with patch.dict(g,generate_local=fake_generation):
  mechanism=g['answer_manual']('How does TJA work?')
  check('mechanism question does not reuse definition',mechanism['status']=='verified' and not g['last_rag_metrics']['cache_hit'])
  with patch.dict(g,generate_local=forbidden,prepare_evidence=forbidden):
   same=g['answer_manual']('How does Traffic Jam Assist work?')
   check('equivalent mechanism question uses cache',same['status']=='verified' and g['last_rag_metrics']['cache_hit'])
check('overview retains documented emergency capability','emergency' in r['answer'].lower())
for q in ['What does TJA do when the driver presses the accelerator?', 'What are the operating conditions of Traffic Jam Assist?', 'What is the toll payment capability of TJA?']:
 check('specific or unsupported question not overview cache '+q,not g['is_pure_feature_question'](g['resolve_question'](q)))
check('different feature has distinct subject',g['query_section']('What is TJA?')!=g['query_section']('What is LCA?'))
g['clear_answer_cache']()
with patch.dict(g,prepare_evidence=lambda *a:[]):check('missing evidence abstains',g['answer_manual']('missing manual evidence')['status']=='insufficient_evidence')
check('empty message',g['answer_manual']('')['status']=='empty')
g['clear_answer_cache']()
history=[]
questions=['What does Lane Tracing Assist do?', 'Explain Traffic Jam Assist.', 'What if I accelerate?', 'When does it cancel?', 'Can an expired connected services contract prevent wireless software updates?', 'What should I use to clean the radar sensor cover?', 'What should I do after a strong impact to the driver monitor camera?', 'When can Lane Change Assist cancel if the turn signal lever is moved in the opposite direction?', 'Can the Emergency Driving Stop System be canceled if the driver presses the brake pedal?', 'Can Traffic Jam Assist pay tolls?']
for q in questions:
 t=time.perf_counter();r=g['answer_manual'](q,history=history);elapsed=time.perf_counter()-t;metrics=copy.deepcopy(g['last_rag_metrics']);history.extend([dict(role='user',content=q),dict(role='assistant',content=r['answer'])]);row={'question':q,'result':r,'metrics':metrics,'elapsed_seconds':round(elapsed,4)};real.append(row)
 print('REAL',json.dumps({'question':q,'answer':r['answer'],'status':r['status'],'pages':r['pages'],'seconds':metrics['total_seconds'],'retrieval':metrics.get('retrieval_seconds'),'selection':metrics.get('selection_seconds'),'generation':metrics.get('generation_seconds'),'validation':metrics.get('verification_seconds')},ensure_ascii=False),flush=True);save()
a=real[0]['result']; text=a['answer'].lower();check('real Lane Tracing preserves road and operating restrictions',a['status']=='verified' and 'only' in text and 'highways' in text and 'expressways' in text and 'dynamic radar cruise control' in text and 14 in a['pages'])
a=real[2]['result'];text=a['answer'].lower();check('real acceleration threshold and relevance',a['status']=='verified' and all(t in text for t in ['6 mph','10 km/h','or more','cancel']) and 'lane keeping' not in text)
a=real[3]['result'];check('real cancellation answer marks partial',a['status']=='verified' and 'some documented conditions' in a['answer'] and 'other conditions may also apply' in a['answer'])
for row in real:
 if row['result']['status']=='verified':check('real citation provenance '+row['question'],set(row['result']['pages'])<={c['page'] for c in row['result']['evidence']})
for row in real[4:9]:check('new question answered '+row['question'],row['result']['status']=='verified')
check('unsupported toll remains an abstention',real[9]['result']['status']=='insufficient_evidence' and not real[9]['result']['pages'])
check('expired contract answer retains wireless update condition',all(x in real[4]['result']['answer'].lower() for x in ['expired','wireless']))
check('radar cleaning advice retains soft cloth',all(x in real[5]['result']['answer'].lower() for x in ['soft','cloth']))
check('emergency-stop brake question is answered with condition',all(x in real[8]['result']['answer'].lower() for x in ['brake','cancel']))
check('real inspection action included','dealer' in real[6]['result']['answer'].lower() and 'inspect' in real[6]['result']['answer'].lower())
lca_answer=real[7]['result']['answer'].lower()
check('real lane change keeps possibility and distinct conditions',any(w in lca_answer for w in ['may','might','can']) and 'opposite direction' in lca_answer and not ('collision' in lca_answer and 'approach' not in lca_answer))
save();print('DONE',sum(c['passed'] for c in checks),'/',len(checks),'real model calls',sum(r['metrics'].get('ollama_calls',0) for r in real),flush=True)
