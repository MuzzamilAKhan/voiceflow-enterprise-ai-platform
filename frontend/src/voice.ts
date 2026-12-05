import type {Outcome} from './api';
export interface VoiceHandlers {stage:(s:string)=>void;transcript:(s:string)=>void;result:(o:Outcome)=>void;error:(s:string)=>void;closed:()=>void}
export class VoiceSession {
 private stream?:MediaStream;private context?:AudioContext;private source?:MediaStreamAudioSourceNode;private worklet?:AudioWorkletNode;private socket?:WebSocket;private timer?:ReturnType<typeof setTimeout>;private flush?:()=>void;private stopping=false;private closed=false;
 constructor(private handlers:VoiceHandlers){}
 async start(cid:string,maxSeconds:number){try{
  this.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});if(this.closed){this.stream.getTracks().forEach(t=>t.stop());return}
  this.context=new AudioContext({sampleRate:16000});await this.context.audioWorklet.addModule('/assets/pcm-worklet.js');await this.context.resume();
  this.socket=new WebSocket(`${location.protocol==='https:'?'wss:':'ws:'}//${location.host}/ws/voice`);const ws=this.socket;
  await new Promise<void>((resolve,reject)=>{const timer=setTimeout(()=>reject(new Error('Connection timeout')),8000);ws.onopen=()=>{clearTimeout(timer);resolve()};ws.onerror=()=>{clearTimeout(timer);reject(new Error('Connection failed'))};ws.onclose=()=>{clearTimeout(timer);reject(new Error('Connection closed'))}});
  ws.onclose=()=>{void this.close()};ws.onerror=()=>this.handlers.error('Voice connection error');ws.onmessage=(e)=>{try{const m=JSON.parse(String(e.data));if(m.type==='stage')this.handlers.stage(m.stage);if(m.type==='transcript')this.handlers.transcript(m.text);if(m.type==='result')this.handlers.result(m as Outcome);if(m.type==='error')this.handlers.error(m.message)}catch{this.handlers.error('Invalid voice response')}};
  ws.send(JSON.stringify({conversation_id:cid,request_id:crypto.randomUUID(),sample_rate:this.context.sampleRate,consent:true}));this.source=this.context.createMediaStreamSource(this.stream);this.worklet=new AudioWorkletNode(this.context,'pcm-processor');
  this.worklet.port.onmessage=e=>{if(e.data==='flushed'){this.flush?.();return}if(ws.readyState===WebSocket.OPEN){if(ws.bufferedAmount>262144){this.handlers.error('Network too slow');ws.close();return}ws.send(e.data)}};
  const gain=this.context.createGain();gain.gain.value=0;this.source.connect(this.worklet).connect(gain).connect(this.context.destination);this.timer=setTimeout(()=>void this.stop(),(maxSeconds-1)*1000);this.handlers.stage('Listening…');
 }catch(e){this.handlers.error(e instanceof Error?e.message:'Microphone failed');await this.close()}}
 async stop(){if(this.stopping||this.closed)return;this.stopping=true;this.handlers.stage('Finalizing transcript…');this.source?.disconnect();if(this.worklet){await new Promise<void>(resolve=>{const timer=setTimeout(resolve,400);this.flush=()=>{clearTimeout(timer);resolve()};this.worklet?.port.postMessage('flush')})}if(this.socket?.readyState===WebSocket.OPEN)this.socket.send('stop');await this.releaseAudio()}
 private async releaseAudio(){clearTimeout(this.timer);this.stream?.getTracks().forEach(t=>t.stop());try{this.worklet?.disconnect();this.source?.disconnect();if(this.context&&this.context.state!=='closed')await this.context.close()}catch{/* already closed */}}
 async close(){if(this.closed)return;this.closed=true;if(this.socket&&this.socket.readyState<2)this.socket.close();await this.releaseAudio();this.handlers.closed()}
}
