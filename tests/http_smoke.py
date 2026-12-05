"""Real HTTP against a Uvicorn process, not TestClient. Uses an isolated temporary DB."""
import os,subprocess,sys,tempfile,time,socket,uuid
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from voiceflow.store import Store
with tempfile.TemporaryDirectory() as tmp:
    with socket.socket() as sock: sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'; db=f'sqlite:///{Path(tmp)/"smoke.db"}'
    st=Store(db); st.create_user('smoke','test-password-long'); st.engine.dispose()
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env={**os.environ,'DATABASE_URL':db,'VOICEFLOW_MODE':'demo','APP_ORIGIN':url,'SECURE_COOKIE':'false','DAILY_TURNS':'100'},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=url,timeout=5) as c:
            for _ in range(100):
                try:
                    if c.get('/health').status_code==200: break
                except httpx.HTTPError: time.sleep(.1)
            else: raise RuntimeError('startup failed')
            assert c.get('/').status_code==200 and c.get('/assets/app.js').status_code==200 and c.get('/assets/pcm-worklet.js').status_code==200 and c.get('/ready').status_code==200; print('PASS: live server, HTML, JS, audio worklet, database readiness')
            assert c.post('/api/login',json={'username':'smoke','password':'test-password-long'}).status_code==200
            cid=c.post('/api/conversations',json={'title':'Smoke'}).json()['id']; print('PASS: real HTTP login and conversation creation')
            def send(text): return c.post('/api/turns',json={'conversation_id':cid,'request_id':str(uuid.uuid4()),'text':text}).json()['turn']
            assert 'Shipped' in send('VF-1001')['reply']; assert send('refund')['intent']=='escalate'; print('PASS: order lookup and refund escalation')
            assert c.get('/api/metrics').json()['complete']==2 and len(c.get('/api/conversations/'+cid).json())==2; t=c.get('/api/escalations').json()[0]; assert c.post('/api/escalations/'+t['id']+'/close').status_code==200; print('PASS: persisted history, metrics and escalation closure')
            assert c.post('/api/evaluate',json={'reference':'a b c','hypothesis':'a c'}).json()['wer']==1/3; assert c.post('/api/logout').status_code==200; assert c.get('/api/me').status_code==401; print('PASS: WER evaluation and session revocation')
    finally: proc.terminate(); proc.wait(timeout=10)
