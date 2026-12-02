"""Current restoration checks; real outputs remain separate from controlled tests."""
import json,time,re,copy,pathlib,types,threading
from unittest.mock import patch

def main():
    global g
    n=json.loads(pathlib.Path('rag_chatbot.ipynb').read_text(encoding='utf-8')); g={}; t=time.perf_counter()
    for i in range(1,6): exec(compile(''.join(n['cells'][i]['source']),f'cell{i}','exec'),g)
    print('STARTUP_SECONDS',round(time.perf_counter()-t,3),flush=True)
    checks=[]
    def check(name,ok):
        checks.append({'name':name,'passed':bool(ok)}); print('CHECK',name,bool(ok),flush=True)
        assert ok,name
    def forbidden(*a,**k): raise AssertionError('Conversational route touched RAG/model')
    casual=['Hello','Hi','Hey','How are you?',"What's up?","What's going on?",'Good morning','Thank you','Thanks!','Goodbye','What can you do?']
    with patch.dict(g,search_manual_v7=forbidden,ollama_json=forbidden):
        for q in casual: check('conversation '+q,g['answer_manual'](q)['status']=='conversation')
    for q in ['Hey, what happens if I press the accelerator while Traffic Jam Assist is active?',"What's going on with the lane change system?",'How are you supposed to activate Traffic Jam Assist?']:
        check('mixed message remains manual '+q,g['conversational_reply'](q) is None)
    check('short topic resolves',g['query_section']('What is traffic jam?')=='Traffic Jam Assist')
    hist=[{'role':'assistant','content':[{'type':'text','text':'Traffic Jam Assist helps with driving.'}]}]
    check('structured history followup', 'Traffic Jam Assist' in g['resolve_question']("Can I press the accelerator while it's active?",hist))
    check('different context different cache query',g['resolve_question']('When does it cancel?',hist)!=g['resolve_question']('When does it cancel?',[{'role':'assistant','content':'Lane Change Assist'}]))
    with patch.dict(g,search_manual_v7=lambda *a,**k:[]): check('missing evidence',g['answer_manual']('test no evidence')['status']=='insufficient_evidence')
    # Generic synthetic source checks: not application facts or model inference proof.
    ev={1:{'page':28,'text':'When the speed is approximately 6 mph (10 km/h) or more, this function will be canceled.'}}
    valid={'supported':True,'answer':'This function will be canceled when the speed is approximately 6 mph (10 km/h) or more.','pages':[28]}
    for name,modify in [('invalid citation',lambda c:c.update(pages=[999])),('invented measurement',lambda c:c.update(answer='This function is canceled at 80 mph.')),('threshold omitted',lambda c:c.update(answer='This function will be canceled.'))]:
        bad=copy.deepcopy(valid); modify(bad)
        try:
            outcome=g['verify_generated'](bad,ev,{})
            ok=outcome is None
        except ValueError: ok=True
        check(name,ok)
    # HTTP failures/malformed generation are controlled exceptions at the model boundary.
    selected=[{'page':28,'text':g['manual_pages_v3'][27]['text']}]
    for name,error,status in [('connection',g['requests'].ConnectionError(),'unavailable'),('timeout',g['requests'].Timeout(),'timeout'),('malformed',ValueError('malformed JSON'),'insufficient_evidence')]:
        def fail(*a,error=error,**k): raise error
        with patch.dict(g,search_manual_v7=lambda *a,**k:selected,ollama_json=fail):
            r=g['answer_manual']('controlled '+name); check(name,r['status']==status and not r['pages'])
            check(name+' not cached',not g['answer_cache'])
    ui=''.join(n['cells'][6]['source']); exec(ui[:ui.index('premium_chatbot.launch(')],g)
    old=json.loads(pathlib.Path('rag_chatbot.backup-20261111-163742.ipynb').read_text(encoding='utf-8')); oldui=''.join(old['cells'][5]['source'])
    check('original CSS preserved',re.search(r'premium_css = """(.*?)"""',oldui,re.S).group(1)==re.search(r'premium_css = """(.*?)"""',ui,re.S).group(1))
    check('pre-repair components preserved',ui[ui.index('with gr.Blocks('):ui.index('    send_event =')]==''.join(json.loads(pathlib.Path('rag_chatbot.backup-20261111-175832.ipynb').read_text(encoding='utf-8'))['cells'][6]['source']).split('    send_event =')[0].split('with gr.Blocks(',1)[1].join(['with gr.Blocks(','']))
    app,url,_=g['premium_chatbot'].launch(inbrowser=False,inline=False,share=False,server_name='127.0.0.1',prevent_thread_lock=True,css=g['premium_css'],enable_monitoring=False,quiet=True)
    from gradio_client import Client
    client=Client(url,verbose=False); history=[]; real=[]
    sequence=['Hello','How are you?',"What's up?",'What is traffic jam?',"Can I press the accelerator while it's active?",'Can it pay tolls?','Thanks!']
    for q in sequence:
        start=time.perf_counter(); response=client.predict(q,history,api_name='/respond_to_message'); history=response[1]
        answer=g['message_text'](history[-1]['content']); row={'question':q,'answer':answer,'client_seconds':round(time.perf_counter()-start,3),'metrics':copy.deepcopy(g['last_rag_metrics'])}; real.append(row)
        print('REAL_CONVERSATION',json.dumps(row,ensure_ascii=False),flush=True)
    pathlib.Path('restoration_results.json').write_text(json.dumps({'checks':checks,'conversation':real,'url':url},ensure_ascii=False,indent=2),encoding='utf-8')
    g['premium_chatbot'].close()

if __name__=='__main__': main()
