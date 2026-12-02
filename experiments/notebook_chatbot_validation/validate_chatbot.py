"""Focused local QA. Real inference results are recorded separately from mocks."""
import json, time, pathlib, re, copy, types
from unittest.mock import patch
n=json.loads(pathlib.Path('rag_chatbot.ipynb').read_text(encoding='utf-8'))
g={}
started=time.perf_counter()
for i in range(1,6): exec(compile(''.join(n['cells'][i]['source']),f'cell{i}','exec'),g)
print('STARTUP',time.perf_counter()-started,flush=True)
checks=[]
def check(name, condition):
    checks.append({'test':name,'passed':bool(condition)})
    print('CHECK',name,bool(condition),flush=True)
# UI construction without opening a browser or server; test real Blocks callback graph.
ui=''.join(n['cells'][6]['source'])
exec(ui[:ui.index('premium_chatbot.launch(')],g)
backup=json.loads(sorted(pathlib.Path('.').glob('rag_chatbot.backup-*.ipynb'))[-1].read_text(encoding='utf-8'))
old=''.join(backup['cells'][6]['source'])
check('CSS unchanged', re.search(r'premium_css = """(.*?)"""',old,re.S).group(1)==re.search(r'premium_css = """(.*?)"""',ui,re.S).group(1))
check('component tree and HTML unchanged',old[old.index('with gr.Blocks('):old.index('    send_event =')]==ui[ui.index('with gr.Blocks('):ui.index('    send_event =')])
with patch.dict(g,search_manual_v7=lambda *a,**k: (_ for _ in ()).throw(AssertionError('retrieval invoked')),ollama_json=lambda *a,**k: (_ for _ in ()).throw(AssertionError('inference invoked'))):
    for q in ['Hello','Hi','Hey','Good morning','Good evening','Thank you','Thanks','Goodbye','What can you help me with?']:
        r=g['answer_manual'](q); check('conversation '+q,r['status']=='conversation' and not r['pages'])
    check('weather',g['answer_manual']("What's the weather today?")['status']=='out_of_scope')
    check('empty',g['answer_manual']('')['status']=='empty')
    check('long input',g['answer_manual']('x'*1201)['status']=='invalid')
check('greeting plus question uses RAG',g['conversational_reply']('Hi, can you explain Traffic Jam Assist?') is None)
# Fake model response: test provenance checks and cache rather than model factual ability.
selected=[{'page':28,'text':g['manual_pages_v3'][27]['text']}]
original=g['ollama_json']
with patch.dict(g,search_manual_v7=lambda *a,**k:selected,evidence_answerability=lambda *a:10):
    ev=g['source_evidence'](selected)
    eid=next(i for i,e in ev.items() if '6 mph' in e['text'])
    with patch.dict(g,ollama_json=lambda *a,**k:{'supported':True,'excerpt_ids':[eid]}):
        a=g['answer_manual']('mock cache supported'); b=g['answer_manual'](' MOCK cache supported ')
        check('validated exact normalized cache',a==b and g['last_rag_metrics']['cache_hit'])
        check('context cache isolation',g['resolve_question']('When does it cancel?',[{'role':'user','content':'What does LCA do?'}])!=g['resolve_question']('When does it cancel?',[{'role':'user','content':'What does Traffic Jam Assist do?'}]))
        check('pre-cancelled',g['answer_manual']('mock cancel',cancelled=lambda:True)['status']=='cancelled')
    for label, fake, expected in [
        ('invalid IDs',lambda *a,**k:{'supported':True,'excerpt_ids':[9999]},'error'),
        ('malformed flag',lambda *a,**k:{'supported':'yes','excerpt_ids':[eid]},'error'),
        ('unsupported',lambda *a,**k:{'supported':False,'excerpt_ids':[]},'insufficient_evidence'),
        ('unavailable',lambda *a,**k:(_ for _ in ()).throw(g['requests'].ConnectionError()),'unavailable'),
        ('timeout',lambda *a,**k:(_ for _ in ()).throw(g['requests'].Timeout()),'timeout')]:
        with patch.dict(g,ollama_json=fake):
            r=g['answer_manual']('mock '+label)
            check(label,r['status']==expected and not r['pages'])
            check(label+' not cached',not g['last_rag_metrics']['cache_hit'])
# Session cancellation and duplicate callback admission (mocks).
req=types.SimpleNamespace(session_hash='qa')
fake_progress=lambda *a,**k:None
fn=g['respond_to_message']
first=fn('A manual question',[],req,progress=fake_progress); next(first)
duplicate=fn('A manual question',[],req,progress=fake_progress)
check('duplicate admission',list(duplicate)==[])
g['cancel_session'](req)
with patch.dict(g,toyota_chat_backend=lambda *a,**k:'mock answer'):
    check('clear discards active answer',list(first)==[])
check('toggle open/minimize',g['premium_toggle'](False)[0] and not g['premium_toggle'](True)[0])
g['clear_answer_cache']()
# Reject cross-system evidence even when the model marks it supported.
with patch.dict(g,search_manual_v7=lambda *a,**k:[{'page':28,'text':g['manual_pages_v3'][27]['text']},{'page':19,'text':g['manual_pages_v3'][18]['text']}],evidence_answerability=lambda *a:10):
    with patch.dict(g,source_evidence=lambda *a:{1:{'page':28,'text':'First source paragraph'},2:{'page':19,'text':'Second source paragraph'}},ollama_json=lambda *a,**k:{'supported':True,'excerpt_ids':[1,2]}):
        r=g['answer_manual']('mock ambiguous mixed systems')
        check('mixed-section output rejected',r['status']=='insufficient_evidence' and not r['pages'])
        check('mixed-section rejection not cached',not g['answer_cache'])
real=[]
cases=[
('accelerator','Can Traffic Jam Assist still operate when I press the accelerator pedal?',None),
('overview','What does Traffic Jam Assist do?',None),
('greeting_question','Hi, can you explain Traffic Jam Assist?',None),
('gas_paraphrase','Does pushing the gas pedal switch off Traffic Jam Assist?',None),
('followup','When does it cancel?',[{'role':'user','content':'What does Traffic Jam Assist do?'}]),
('unsupported','Can Traffic Jam Assist automatically pay tolls?',None),
('unsupported_paraphrase','Does Traffic Jam Assist automatically pay highway tolls?',None),
('lca','Can Lane Change Assist operate if another vehicle is detected in the target lane?',None),
('tda','What precautions apply when Trailer Driving Assist is used?',None),
('camera','When might the driver monitor not operate properly?',None)]
for label,q,h in cases:
    r=g['answer_manual'](q,history=h)
    record={'test':label,'question':q,'result':r,'metrics':copy.deepcopy(g['last_rag_metrics'])}
    real.append(record); print('REAL',json.dumps(record,ensure_ascii=False),flush=True)
    if label=='accelerator':
        again=g['answer_manual'](q)
        check('real cache response identical',again==r and g['last_rag_metrics']['cache_hit'])
        print('REAL_CACHE',g['last_rag_metrics'],flush=True)
pathlib.Path('audit_results.json').write_text(json.dumps({'checks':checks,'real':real},ensure_ascii=False,indent=2),encoding='utf-8')
g['premium_chatbot'].close()
