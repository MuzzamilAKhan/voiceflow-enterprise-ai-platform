import uuid, pytest
from fastapi.testclient import TestClient
from voiceflow.app import create_app
from voiceflow.config import Settings
from voiceflow.providers import Providers, ProviderError
from voiceflow.evaluation import wer
from starlette.websockets import WebSocketDisconnect

def new_id(): return str(uuid.uuid4())
@pytest.fixture
def setup(tmp_path):
    s=Settings(database_url=f'sqlite:///{tmp_path}/test.db',daily_turns=8)
    app=create_app(s); app.state.store.create_user('alice','strong-password-1'); app.state.store.create_user('bob','strong-password-2')
    with TestClient(app) as c:
        assert c.post('/api/login',json={'username':'alice','password':'strong-password-1'}).status_code==200
        cid=c.post('/api/conversations',json={'title':'test'}).json()['id']
        yield c,app,cid

def send(c,cid,text,rid=None): return c.post('/api/turns',json={'conversation_id':cid,'request_id':rid or new_id(),'text':text})

def test_auth_and_isolation(setup):
    c,app,cid=setup
    assert send(c,cid,'order VF-1001').status_code==200
    with TestClient(app) as other:
        assert other.get('/api/metrics').status_code==401
        assert other.post('/api/login',json={'username':'bob','password':'wrong'}).status_code==401
        assert other.post('/api/login',json={'username':'bob','password':'strong-password-2'}).status_code==200
        assert other.get('/api/conversations').json()==[]
        assert other.get('/api/conversations/'+cid).status_code==404
        assert send(other,cid,'hello').status_code==404
        assert other.delete('/api/conversations/'+cid).status_code==404

def test_order_and_history(setup):
    c,_,cid=setup
    r=send(c,cid,'Where is order VF-1001?').json()
    assert 'Shipped' in r['turn']['reply'] and r['turn']['status']=='complete'
    assert r['audio'] is None and r['turn']['estimated_usd']==0
    assert c.get('/api/conversations/'+cid).json()[0]['id']==r['turn']['id']
    assert c.get('/api/metrics').json()['complete']==1

def test_escalation_and_idempotency(setup):
    c,_,cid=setup; rid=new_id()
    a=send(c,cid,'I want a refund',rid).json(); b=send(c,cid,'I want a refund',rid).json()
    assert a['turn']['id']==b['turn']['id'] and b['replayed']
    assert send(c,cid,'different',rid).status_code==409
    t=c.get('/api/escalations').json(); assert len(t)==1 and t[0]['status']=='open'
    assert c.post('/api/escalations/'+t[0]['id']+'/close').status_code==200
    assert c.get('/api/metrics').json()['open_escalations']==0
    assert c.delete('/api/conversations/'+cid).status_code==200
    assert c.get('/api/escalations').json()==[]

def test_wer(setup):
    c,_,_=setup
    assert wer('a b c','a c')['wer']==1/3
    assert wer('hello','hello world again')['wer']==2
    assert wer('HELLO, world!','hello world')['wer']==0
    assert c.post('/api/evaluate',json={'reference':'!!!','hypothesis':'test'}).status_code==422

def test_csrf_and_size(setup):
    c,_,cid=setup
    assert c.post('/api/conversations',json={'title':'x'},headers={'Origin':'https://evil.example'}).status_code==403
    assert c.post('/api/turns',content='x'*33000).status_code==413
    assert send(c,cid,' ').status_code==422
    assert 'HttpOnly' in c.post('/api/login',json={'username':'alice','password':'strong-password-1'}).headers['set-cookie']
    assert c.post('/api/logout').status_code==200
    assert c.get('/api/me').status_code==401

def test_quota_survives_deletion(setup):
    c,_,cid=setup
    for _ in range(8): assert send(c,cid,'hello').status_code==200
    assert c.delete('/api/conversations/'+cid).status_code==200
    cid=c.post('/api/conversations',json={'title':'new'}).json()['id']
    assert send(c,cid,'hello').status_code==429

def test_websocket_auth_and_demo(setup):
    c,_,cid=setup
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect('/ws/voice',headers={'Origin':'https://evil.example'}): pass
    with c.websocket_connect('/ws/voice',headers={'Origin':'http://127.0.0.1:8000'}) as ws:
        assert ws.receive_json()['message']=='microphone_requires_live_mode'

def test_voice_protocol_with_mock_provider(tmp_path):
    class Fake(Providers):
        async def transcribe(self,ws,sample_rate,max_seconds,emit):
            assert sample_rate==16000
            assert (await ws.receive())['bytes']==b'\x00\x00'*20
            await emit({'type':'transcript','text':'Where is order VF-1001','final':False})
            assert (await ws.receive())['text']=='stop'
            return 'Where is order VF-1001',.00125
        async def speak(self,text): return b'RIFFmock'
    s=Settings(database_url=f'sqlite:///{tmp_path}/voice.db',mode='live',deepgram_key='fake')
    app=create_app(s,Fake(s)); app.state.store.create_user('alice','strong-password-1')
    with TestClient(app) as c:
        c.post('/api/login',json={'username':'alice','password':'strong-password-1'})
        cid=c.post('/api/conversations',json={'title':'voice'}).json()['id']
        with c.websocket_connect('/ws/voice',headers={'Origin':s.origin}) as ws:
            ws.send_json({'conversation_id':cid,'request_id':new_id(),'sample_rate':16000,'consent':True}); assert ws.receive_json()['stage']=='listening'; ws.send_bytes(b'\x00\x00'*20); assert ws.receive_json()['type']=='transcript'; ws.send_text('stop'); assert ws.receive_json()['stage']=='thinking'; assert ws.receive_json()['stage']=='speaking'; r=ws.receive_json(); assert r['type']=='result' and r['turn']['source']=='voice' and r['audio'] and r['turn']['estimated_usd'] is None
        assert c.get('/api/metrics').json()['complete']==1

def test_tts_failure_preserves_text_and_ticket(tmp_path):
    class Broken(Providers):
        async def speak(self,text): raise ProviderError('tts_unavailable')
    s=Settings(database_url=f'sqlite:///{tmp_path}/broken.db',mode='live',deepgram_key='fake'); app=create_app(s,Broken(s)); app.state.store.create_user('alice','strong-password-1')
    with TestClient(app) as c:
        c.post('/api/login',json={'username':'alice','password':'strong-password-1'}); cid=c.post('/api/conversations',json={'title':'test'}).json()['id']; r=send(c,cid,'refund').json()
        assert r['turn']['status']=='complete' and r['turn']['error']=='tts_unavailable' and r['audio'] is None
        assert len(c.get('/api/escalations').json())==1
