"""Provider adapters. No secrets or raw provider responses are sent to clients."""
import asyncio, json, re, time
from urllib.parse import urlencode
import httpx
import websockets
from websockets.exceptions import WebSocketException

class ProviderError(Exception): pass

ORDERS={'VF-1001':'Shipped. Estimated delivery in 2–3 business days.', 'VF-1002':'Processing. No shipment has been issued yet.'}
POLICY='Unused items may be returned within 30 days of delivery in this fictional store. Refunds require human review; this assistant cannot issue a refund.'

def route(text):
    """Only allowlisted, read-only tools; human escalation is a local business rule."""
    t=text.lower(); order=re.search(r'\bVF-\d{4}\b',text.upper())
    if re.search(r'\b(refund|return|chargeback|human|manager|complaint|escalat\w*)\b',t):
        return 'escalate', POLICY+' A human-review ticket will be created.'
    if order: return 'lookup_order', ORDERS.get(order.group(),'No matching fictional order was found. Please check the reference.')
    if 'order' in t or 'track' in t or 'ship' in t: return 'order_reference','Please provide a fictional order ID, for example VF-1001.'
    if 'hours' in t or 'open' in t: return 'hours','The fictional support desk is open Monday to Friday, 9 AM to 5 PM.'
    return 'general','I can help with fictional order tracking, support hours, and refund-policy questions. Do not share personal or payment details.'

class Providers:
    def __init__(self,settings): self.s=settings
    async def answer(self,text,history):
        intent,fact=route(text)
        # Escalations and known facts never rely on an LLM to authorize or invent an action.
        if self.s.mode=='demo' or not self.s.openai_key or intent!='general': return fact,intent,0,0
        messages=[{'role':'system','content':'You are a fictional store support assistant. Respond in at most 80 words. No personal data, credentials, transactions, or invented policies. You cannot execute actions. Only use this scope: '+fact}]
        for row in history[-6:]:
            if row['status']=='complete': messages.extend([{'role':'user','content':row['text']},{'role':'assistant','content':row['reply']}])
        messages.append({'role':'user','content':text})
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r=await c.post('https://api.openai.com/v1/chat/completions',headers={'Authorization':'Bearer '+self.s.openai_key},json={'model':self.s.llm_model,'messages':messages,'max_completion_tokens':250}); r.raise_for_status(); data=r.json()
            answer=data['choices'][0]['message']['content']; usage=data.get('usage',{})
            if not isinstance(answer,str) or not answer.strip(): raise ValueError('empty reply')
            return answer[:1200],intent,int(usage.get('prompt_tokens',0)),int(usage.get('completion_tokens',0))
        except (httpx.HTTPError,KeyError,TypeError,ValueError,IndexError) as exc: raise ProviderError('agent_unavailable') from exc
    async def speak(self,text):
        if self.s.mode=='demo': return None
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r=await c.post('https://api.deepgram.com/v1/speak',params={'model':self.s.tts_model,'encoding':'linear16','container':'wav'},headers={'Authorization':'Token '+self.s.deepgram_key},json={'text':text}); r.raise_for_status()
            if not r.content.startswith(b'RIFF') or len(r.content)>8_000_000: raise ValueError('invalid wave')
            return r.content
        except (httpx.HTTPError,ValueError) as exc: raise ProviderError('tts_unavailable') from exc
    async def transcribe(self, websocket, sample_rate, max_seconds, emit):
        """Stream raw mono PCM to Deepgram v1, forward interim/final transcripts, then close.
        Returns text and actual transmitted audio duration. No raw audio persistence.
        """
        if self.s.mode!='live': raise ProviderError('microphone_requires_live_mode')
        params={'model':self.s.stt_model,'encoding':'linear16','sample_rate':sample_rate,'channels':1,'interim_results':'true','punctuate':'true','smart_format':'true','endpointing':300}
        url='wss://api.deepgram.com/v1/listen?'+urlencode(params)
        parts=[]; count=0
        try:
            async with websockets.connect(url,additional_headers={'Authorization':'Token '+self.s.deepgram_key},open_timeout=8,close_timeout=2,max_size=2**20) as dg:
                async def send_audio():
                    nonlocal count
                    async with asyncio.timeout(max_seconds+10):
                        while True:
                            try: event=await asyncio.wait_for(websocket.receive(),timeout=4)
                            except TimeoutError:
                                await dg.send(json.dumps({'type':'KeepAlive'})); continue
                            if event['type']=='websocket.disconnect': raise ProviderError('client_disconnected')
                            chunk=event.get('bytes')
                            if chunk is not None:
                                if not chunk or len(chunk)%2 or len(chunk)>65536: raise ProviderError('invalid_audio_frame')
                                count+=len(chunk)
                                if count>sample_rate*2*max_seconds: raise ProviderError('audio_limit_exceeded')
                                await dg.send(chunk)
                            elif event.get('text')=='stop':
                                await dg.send(json.dumps({'type':'CloseStream'})); return
                            else: raise ProviderError('invalid_audio_message')
                async def read_audio():
                    async for raw in dg:
                        data=json.loads(raw)
                        if data.get('type')=='Error': raise ProviderError('stt_provider_error')
                        if data.get('type')!='Results': continue
                        alternatives=data.get('channel',{}).get('alternatives',[])
                        text=alternatives[0].get('transcript','').strip() if alternatives else ''
                        if text and data.get('is_final'): parts.append(text)
                        if text: await emit({'type':'transcript','text':' '.join(parts) if data.get('is_final') else ' '.join(parts+[text]),'final':bool(data.get('is_final'))})
                sender=asyncio.create_task(send_audio()); reader=asyncio.create_task(read_audio())
                try:
                    done,_=await asyncio.wait({sender,reader},return_when=asyncio.FIRST_COMPLETED)
                    if reader in done and sender not in done:
                        await reader; raise ProviderError('stt_closed_early')
                    await sender; await asyncio.wait_for(reader,8)
                finally:
                    for task in (sender,reader):
                        if not task.done(): task.cancel()
                    await asyncio.gather(sender,reader,return_exceptions=True)
        except ProviderError: raise
        except (OSError,TimeoutError,WebSocketException,ValueError) as exc: raise ProviderError('stt_unavailable') from exc
        return ' '.join(parts).strip(),count/(sample_rate*2)
