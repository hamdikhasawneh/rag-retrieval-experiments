"""Deterministic checks and limited real local inference; no model downloads."""
import ast,copy,json,re,sys,time,types
from pathlib import Path
from unittest.mock import patch
sys.stdout.reconfigure(encoding='utf-8')
n=json.loads(Path('rag_chatbot.ipynb').read_text(encoding='utf-8'));g={};checks=[];real=[]
def check(name,ok):
 checks.append({'name':name,'passed':bool(ok)});print('CHECK',name,bool(ok),flush=True)
def record():
 Path('repair_validation.json').write_text(json.dumps({'checks':checks,'real_local_calls':real,'startup_seconds':startup},ensure_ascii=False,indent=2),encoding='utf-8')
t=time.perf_counter()
for i in range(1,6):exec(compile(''.join(n['cells'][i]['source']),f'cell{i}','exec'),g)
startup=round(time.perf_counter()-t,3)
def forbidden(*a,**k):raise AssertionError('unexpected retrieval or inference')
with patch.dict(g,search_manual_v7=forbidden,ollama_json=forbidden):
 for q in ['Hello','Hi','Hey','How are you?',"What's up?","What's going on?",'Good morning','Thank you','Thanks!','Goodbye','What can you do?']:
  check('conversation '+q,g['answer_manual'](q)['status']=='conversation')
for q in ['Hey, what happens if I press the accelerator while Traffic Jam Assist is active?',"What's going on with the lane change system?",'How are you supposed to activate Traffic Jam Assist?']:
 check('mixed greeting routes to manual '+q,g['conversational_reply'](q) is None)
check('topic alias',g['query_section']('What is traffic jam?')=='Traffic Jam Assist')
h=[{'role':'user','content':'Traffic Jam Assist'},{'role':'assistant','content':[{'type':'text','text':'Traffic Jam Assist is assistance.'}]}]
check('structured history','Traffic Jam Assist' in g['resolve_question']("Can I press the accelerator while it's active?",h))
check('cache context isolation',g['resolve_question']('When does it cancel?',h)!=g['resolve_question']('When does it cancel?',[{'role':'user','content':'Lane Change Assist'}]))
with patch.dict(g,search_manual_v7=lambda *a,**k:[]):check('missing evidence',g['answer_manual']('A missing rule')['status']=='insufficient_evidence')
# Valid current response shape: these cases must actually reach their intended checks.
ev={1:{'page':28,'text':'When the speed is approximately 6 mph (10 km/h) or more, this function will be canceled.'}}
for name,answer,pages in [('invalid citation','This function will be canceled.',[999]),('invented measurement','This function will be canceled at 80 mph.',[28]),('omitted cancellation condition','This function will be canceled.',[28])]:
 try:r=g['verify_generated']({'supported':True,'answer':answer,'qualification':'','pages':pages},ev,{});ok=r is None
 except ValueError:ok=True
 check(name,ok)
selected=[{'page':28,'text':g['manual_pages_v3'][27]['text']}]
for name,error,status in [('timeout',g['requests'].Timeout(),'timeout'),('unavailable',g['requests'].ConnectionError(),'unavailable'),('malformed',ValueError('malformed JSON'),'insufficient_evidence')]:
 g['clear_answer_cache']()
 def fail(*a,error=error,**k):raise error
 with patch.dict(g,search_manual_v7=lambda *a,**k:selected,ollama_json=fail):
  check(name,g['answer_manual']('controlled '+name)['status']==status);check(name+' not cached',not g['answer_cache'])
ui=''.join(n['cells'][6]['source']);old=json.loads(Path('rag_chatbot.backup-20261111-163742.ipynb').read_text(encoding='utf-8'));oldui=''.join(old['cells'][5]['source'])
check('original CSS exact equality',re.search(r'premium_css = """(.*?)"""',ui,re.S).group(1)==re.search(r'premium_css = """(.*?)"""',oldui,re.S).group(1))
prior=json.loads(Path('rag_chatbot.backup-20261111-182256-repair.ipynb').read_text(encoding='utf-8'))
check('UI cell byte for byte source equality',n['cells'][6]['source']==prior['cells'][6]['source'])
exec(ui[:ui.index('premium_chatbot.launch(')],g)
req=types.SimpleNamespace(session_hash='repair-validation')
g['active_requests'][req.session_hash]=g['threading'].Event()
check('duplicate callback suppressed',list(g['respond_to_message']('What is Traffic Jam Assist?',[],req,lambda *a,**k:None))==[])
token=g['active_requests'][req.session_hash];g['cancel_session'](req);check('clear marks active request cancelled',token.is_set());g['active_requests'].clear()
check('toggle open and close',g['premium_toggle'](False)[0] is True and g['premium_toggle'](True)[0] is False)
history=[]
for q in ['Hello','How are you?',"What's up?",'What is traffic jam?',"Can I press the accelerator while it's active?",'Can it pay tolls?','Thanks!']:
 r=g['answer_manual'](q,history=history);history.extend([{'role':'user','content':q},{'role':'assistant','content':r['answer']}]);row={'question':q,'result':r,'metrics':copy.deepcopy(g['last_rag_metrics'])};real.append(row);print('REAL',json.dumps(row,ensure_ascii=False),flush=True);record()
check('real overview generated',real[3]['result']['status']=='verified' and 'some' in real[3]['result']['answer'].lower())
a=real[4]['result'];check('real accelerator threshold',a['status']=='verified' and all(v in a['answer'] for v in ['6 mph','10 km/h']) and 'cancel' in a['answer'].lower())
check('real toll abstention',real[5]['result']['status']=='insufficient_evidence' and not real[5]['result']['pages'])
for q in ['What is traffic jam?','What happens if I use the gas pedal with Traffic Jam Assist on?','Can Lane Change Assist operate when a vehicle is detected in the target lane?','What is Trailer Driving Assist?']:
 r=g['answer_manual'](q);row={'question':q,'result':r,'metrics':copy.deepcopy(g['last_rag_metrics'])};real.append(row);print('REAL',json.dumps(row,ensure_ascii=False),flush=True);record()
check('repeat cache hit',real[7]['metrics']['cache_hit'])
for row in real:
 if row['result']['status']=='verified':check('citation range '+row['question'],bool(row['result']['pages']) and all(1<=p<=30 for p in row['result']['pages']))
record();g['premium_chatbot'].close();print('DONE',sum(c['passed'] for c in checks),len(checks),flush=True)
