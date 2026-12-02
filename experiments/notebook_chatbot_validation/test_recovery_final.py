"""Focused local recovery validation. Real inference is identified separately."""
import ast,copy,json,re,sys,time,types
from pathlib import Path
from unittest.mock import patch
sys.stdout.reconfigure(encoding='utf-8')
n=json.loads(Path('rag_chatbot.ipynb').read_text(encoding='utf-8'));g={};checks=[];real=[]
def check(name,value):
 checks.append(dict(name=name,passed=bool(value)));print('CHECK',name,bool(value),flush=True)
def save():
 Path('recovery_results.final.json').write_text(json.dumps(dict(checks=checks,real=real,startup_seconds=startup,retrieval_benchmark=retrieval_benchmark),ensure_ascii=False,indent=2),encoding='utf-8')
t=time.perf_counter()
for i in range(1,6):exec(compile(''.join(n['cells'][i]['source']),f'cell{i}','exec'),g)
startup=round(time.perf_counter()-t,3)
retrieval_benchmark=[]
for query in ['What is Traffic Jam Assist?','Explain use of the accelerator pedal during Traffic Jam Assist.','Can Lane Change Assist operate if another vehicle is in the target lane?']:
 m={};t=time.perf_counter();e=g['prepare_evidence'](query,m)
 retrieval_benchmark.append(dict(question=query,seconds=round(time.perf_counter()-t,6),metrics=m,pages=[c['page'] for c in e.values()]))
print('FINAL_RETRIEVAL_BENCHMARK',json.dumps(retrieval_benchmark),flush=True)
identities=[id(g[k]) for k in ['embedding_model_v3','reranker_v3','nli_model','unit_vectors']]
for i in [3,4]:exec(''.join(n['cells'][i]['source']),g)
check('rerunning index cells reuses model and embedding objects',identities==[id(g[k]) for k in ['embedding_model_v3','reranker_v3','nli_model','unit_vectors']])
def forbidden(*a,**k):raise AssertionError('Unexpected expensive path')
with patch.dict(g,prepare_evidence=forbidden,generate_local=forbidden):
 for q in ['Hello','Hi','Hey','How are you?',"What's up?","What's going on?",'Good morning','Thank you','Thanks','Goodbye','What can you do?']:
  check('casual '+q,g['answer_manual'](q)['status']=='conversation')
 check('weather scope',g['answer_manual']("What's the weather today?")['status']=='out_of_scope')
check('mixed greeting remains RAG',g['conversational_reply']('Hey, can Traffic Jam Assist operate while I press the accelerator?') is None)
h=[dict(role='user',content='Explain Traffic Jam Assist.')]
for q in ['When does it stop working?','What if I accelerate?','Does pressing the gas pedal turn it off?','What about that feature?']:
 check('follow-up '+q,'Traffic Jam Assist' in g['resolve_question'](q,h))
check('context isolation',g['resolve_question']('When does it cancel?',h)!=g['resolve_question']('When does it cancel?',[dict(role='user',content='Explain Lane Change Assist.')]))
with patch.dict(g,prepare_evidence=lambda *a:{}):check('missing evidence',g['answer_manual']('controlled empty evidence')['status']=='insufficient_evidence')
ev={1:dict(page=28,text='Example source.')}
for name,error,status in [('timeout',g['requests'].Timeout(),'timeout'),('connection',g['requests'].ConnectionError(),'unavailable'),('malformed',ValueError('malformed output'),'insufficient_evidence')]:
 def fail(*a,error=error,**k):raise error
 with patch.dict(g,prepare_evidence=lambda *a:ev,generate_local=fail):
  check(name,g['answer_manual']('controlled '+name)['status']==status)
 check(name+' not cached',not g['answer_cache'])
with patch.dict(g,prepare_evidence=lambda *a:ev,generate_local=lambda *a,**k:dict(supported=True,source_ids=[999])):
 check('nonexistent source ID rejected',not g['answer_manual']('controlled invalid source')['pages'])
ui=''.join(n['cells'][6]['source']);old=json.loads(Path('rag_chatbot.backup-20261111-163742.ipynb').read_text(encoding='utf-8'));old_ui=''.join(old['cells'][5]['source'])
check('original CSS identical',re.search(r'premium_css = """(.*?)"""',ui,re.S).group(1)==re.search(r'premium_css = """(.*?)"""',old_ui,re.S).group(1))
prior=json.loads(Path('rag_chatbot.backup-20261112-121339.ipynb').read_text(encoding='utf-8'));prior_ui=''.join(prior['cells'][6]['source'])
check('components and event wiring identical',ui[ui.index('with gr.Blocks('):]==prior_ui[prior_ui.index('with gr.Blocks('):])
exec(ui[:ui.index('premium_chatbot.launch(')],g)
req=types.SimpleNamespace(session_hash='recovery-tests');progress=lambda *a,**k:None
request=g['respond_to_message']('manual question',[],req,progress);next(request)
check('duplicate submission suppressed',list(g['respond_to_message']('duplicate question',[],req,progress))==[])
request.close();check('closed generator releases admission',req.session_hash not in g['active_requests'])
request=g['respond_to_message']('manual question',[],req,progress);next(request);g['cancel_session'](req)
with patch.dict(g,toyota_chat_backend=lambda *a,**k:'late result'):check('clear suppresses late response',list(request)==[])
check('toggle open close',g['premium_toggle'](False)[0] and not g['premium_toggle'](True)[0])
app,url,_=g['premium_chatbot'].launch(inbrowser=False,inline=False,share=False,server_name='127.0.0.1',prevent_thread_lock=True,css=g['premium_css'],enable_monitoring=False,quiet=True)
check('local Gradio HTTP startup',g['local_http'].get(url,timeout=10).status_code==200)
from gradio_client import Client
client=Client(url,verbose=False)
t=time.perf_counter();response=client.predict("What's up?",[],api_name='/respond_to_message');check('real Gradio greeting callback','Not much' in str(response));http_greeting=time.perf_counter()-t
history=[]
sequence=['Hello','How are you?',"What's up?",'What is traffic jam?',"Can I press the accelerator while it's active?",'Can it pay tolls?','Thanks!','What is traffic jam?','When does it cancel?','What if I accelerate?']
more=['Does pressing the gas pedal turn Traffic Jam Assist off?', 'Is Traffic Jam Assist self-driving?', 'How can I check the software version using Toyota App?', 'May I put stickers on the radar sensor cover?', 'What should I do if the windshield in front of the front camera is fogged?', 'What does Lane Tracing Assist do?', 'What does the Emergency Driving Stop System do if the driver cannot continue driving?']
for q in sequence+more:
 r=g['answer_manual'](q,history=history);history.extend([dict(role='user',content=q),dict(role='assistant',content=r['answer'])]);m=copy.deepcopy(g['last_rag_metrics']);real.append(dict(question=q,result=r,metrics=m));print('REAL',json.dumps(dict(question=q,answer=r['answer'],status=r['status'],seconds=m['total_seconds'],retrieval=m.get('retrieval_seconds'),calls=m.get('ollama_calls',0)),ensure_ascii=False),flush=True);save()
check('overview functions and driver responsibility',real[3]['result']['status']=='verified' and all(w in real[3]['result']['answer'].lower() for w in ['lane','acceler','stop','driver']))
a=real[4]['result']['answer'];check('accelerator threshold and inclusivity',all(v in a for v in ['approximately 6 mph','10 km/h','or more','cancel']))
check('unsupported toll no citations',real[5]['result']['status']=='insufficient_evidence' and not real[5]['result']['pages'])
check('repeat final answer uses cache without inference',real[7]['metrics']['cache_hit'] and not real[7]['metrics'].get('ollama_calls'))
for row in real:
 r=row['result']
 if r['pages']:check('citation provenance '+row['question'],set(r['pages'])<={c['page'] for c in r['evidence']} and r['pages']==row['metrics'].get('support_pages',r['pages']))
# Verify a cache hit cannot invoke retrieval or inference and cached content is copied.
with patch.dict(g,prepare_evidence=forbidden,generate_local=forbidden):check('cached answer bypasses expensive path',g['answer_manual']('What is traffic jam?')['status']=='verified')
check('gas-pedal paraphrase threshold',all(w in real[10]['result']['answer'] for w in ['6 mph','10 km/h','or more']))
check('five other manual topics answered',all(row['result']['status']=='verified' for row in real[-5:]))
save();g['premium_chatbot'].close();print('HTTP_GREETING_SECONDS',round(http_greeting,4));print('DONE',sum(c['passed'] for c in checks),'/',len(checks),flush=True)
