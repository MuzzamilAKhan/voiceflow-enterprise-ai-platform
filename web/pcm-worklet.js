class PCMProcessor extends AudioWorkletProcessor {
  constructor(){super();this.buffer=new Int16Array(2048);this.offset=0;this.port.onmessage=(e)=>{if(e.data==='flush'&&this.offset){this.port.postMessage(this.buffer.slice(0,this.offset).buffer);this.offset=0}if(e.data==='flush')this.port.postMessage('flushed')}}
  process(inputs){const channel=inputs[0]?.[0];if(channel){for(const f of channel){const v=Math.max(-1,Math.min(1,f));this.buffer[this.offset++]=v<0?v*32768:v*32767;if(this.offset===this.buffer.length){this.port.postMessage(this.buffer.buffer,[this.buffer.buffer]);this.buffer=new Int16Array(2048);this.offset=0}}}return true}
}
registerProcessor('pcm-processor',PCMProcessor);
