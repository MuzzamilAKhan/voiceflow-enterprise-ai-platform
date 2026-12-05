import asyncio,json,pytest,httpx
from voiceflow.config import Settings
from voiceflow.providers import Providers,ProviderError
import voiceflow.providers as module

@pytest.mark.parametrize('mode',['normal','invalid_frame'])
def test_deepgram_stream_adapter(monkeypatch,mode):
    """Exercise actual adapter protocol without connecting to a paid service."""
    async def run():
        seen=[]; emitted=[]
        class FakeUpstream:
            def __init__(self): self.q=asyncio.Queue()
            async def __aenter__(self): return self
            async def __aexit__(self,*_): pass
            async def send(self,message):
                seen.append(message)
                if isinstance(message,bytes):
                    await self.q.put(json.dumps({'type':'Results','is_final':False,'channel':{'alternatives':[{'transcript':'hello'}]}}))
                elif json.loads(message)['type']=='CloseStream':
                    await self.q.put(json.dumps({'type':'Results','is_final':True,'channel':{'alternatives':[{'transcript':'hello world'}]}})); await self.q.put(None)
            def __aiter__(self): return self
            async def __anext__(self):
                message=await self.q.get()
                if message is None: raise StopAsyncIteration
                return message
        def connect(url,**kw):
            assert url.startswith('wss://api.deepgram.com/v1/listen?') and 'encoding=linear16' in url and 'sample_rate=16000' in url
            assert kw['additional_headers']=={'Authorization':'Token test-key'}
            return FakeUpstream()
        monkeypatch.setattr(module.websockets,'connect',connect)
        class Client:
            def __init__(self): self.events=iter([{'type':'websocket.receive','bytes':b'\0' if mode=='invalid_frame' else b'\0\0'*160},{'type':'websocket.receive','text':'stop'}])
            async def receive(self): return next(self.events)
        async def emit(value): emitted.append(value)
        p=Providers(Settings(mode='live',deepgram_key='test-key'))
        if mode=='invalid_frame':
            with pytest.raises(ProviderError,match='invalid_audio_frame'): await p.transcribe(Client(),16000,30,emit)
        else:
            text,seconds=await p.transcribe(Client(),16000,30,emit)
            assert text=='hello world' and seconds==.01
            assert emitted[0]['final'] is False and emitted[-1]['final'] is True
            assert json.loads(seen[-1])=={'type':'CloseStream'}
    asyncio.run(run())

def test_http_provider_contract(monkeypatch):
    async def run():
        def handler(req):
            payload=json.loads(req.content)
            if req.url.host=='api.openai.com':
                assert req.headers['Authorization']=='Bearer llm-test'; assert payload['messages'][-1]['content']=='What can you do?'
                return httpx.Response(200,json={'choices':[{'message':{'content':'I can help track fictional orders.'}}],'usage':{'prompt_tokens':20,'completion_tokens':8}})
            assert req.url.path=='/v1/speak' and req.url.params['container']=='wav' and req.headers['Authorization']=='Token dg-test'
            return httpx.Response(200,content=b'RIFFmock-wav')
        real=httpx.AsyncClient
        monkeypatch.setattr(module.httpx,'AsyncClient',lambda **kw:real(transport=httpx.MockTransport(handler),**kw))
        p=Providers(Settings(mode='live',deepgram_key='dg-test',openai_key='llm-test'))
        answer,intent,i,o=await p.answer('What can you do?',[])
        assert intent=='general' and (i,o)==(20,8)
        assert await p.speak(answer)==b'RIFFmock-wav'
        assert (await p.answer('refund',[]))[1]=='escalate'
    asyncio.run(run())
