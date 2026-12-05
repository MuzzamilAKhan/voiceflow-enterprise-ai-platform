"""Opt-in paid provider test. Use your own non-sensitive 16-bit mono WAV; never a secret recording."""
import argparse,asyncio,getpass,json,uuid,wave,time
import httpx,websockets
p=argparse.ArgumentParser();p.add_argument('wav');p.add_argument('--reference',required=True);p.add_argument('--url',default='http://127.0.0.1:8000');p.add_argument('--user',default='admin');p.add_argument('--accept-provider-charges',action='store_true',required=True);a=p.parse_args()
async def main():
    with wave.open(a.wav,'rb') as f:
        rate=f.getframerate();seconds=f.getnframes()/rate
        if f.getnchannels()!=1 or f.getsampwidth()!=2 or not 8000<=rate<=48000 or not 0<seconds<29: raise SystemExit('Need mono PCM16 WAV, 8–48kHz, under 29 seconds')
        pcm=f.readframes(f.getnframes())
    async with httpx.AsyncClient(base_url=a.url,timeout=15) as c:
        login=await c.post('/api/login',json={'username':a.user,'password':getpass.getpass('Password: ')});login.raise_for_status()
        me=(await c.get('/api/me')).json();assert me['mode']=='live','Switch server to live mode first'
        conv=await c.post('/api/conversations',json={'title':'Opt-in live voice evaluation'});conv.raise_for_status();cid=conv.json()['id']
        token=c.cookies.get('vf_session');uri=a.url.replace('https://','wss://',1).replace('http://','ws://',1)+'/ws/voice'; start=time.perf_counter()
        async with websockets.connect(uri,origin=a.url.rstrip('/'),additional_headers={'Cookie':'vf_session='+token},max_size=12_000_000) as ws:
            await ws.send(json.dumps({'conversation_id':cid,'request_id':str(uuid.uuid4()),'sample_rate':rate,'consent':True})); first=await ws.recv();print(first)
            if json.loads(first).get('type')=='error': raise RuntimeError(first)
            async def stream():
                step=rate*2//10
                for i in range(0,len(pcm),step): await ws.send(pcm[i:i+step]);await asyncio.sleep(.1)
                await ws.send('stop')
            async def read():
                async for raw in ws:
                    r=json.loads(raw)
                    if r['type']=='error': raise RuntimeError(r['message'])
                    if r['type']=='result': return r
                    if r['type']=='stage': print(r['stage'])
                raise RuntimeError('No result returned')
            _,result=await asyncio.gather(stream(),read())
        turn=result['turn'];assert turn['status']=='complete' and result['audio'],'Provider did not complete STT + agent + TTS'
        ev=await c.post('/api/evaluate',json={'reference':a.reference,'hypothesis':turn['text']});ev.raise_for_status()
        print(json.dumps({'transcript':turn['text'],'reply':turn['reply'],'metrics':ev.json(),'server_ms':turn['total_ms'],'client_wall_ms':round((time.perf_counter()-start)*1000),'estimated_usd':turn['estimated_usd']},indent=2))
        await c.post('/api/logout')
asyncio.run(main())
