export interface Profile {username:string;mode:'demo'|'live';llm_enabled:boolean;llm_provider:'deterministic'|'ollama'|'openai';llm_model:string|null;max_audio_seconds:number}
export interface Conversation {id:string;title:string;created:number}
export interface Turn {id:string;text:string;reply:string;intent:string;status:string;error:string;total_ms:number;source:string;agent_ms:number;input_tokens:number;output_tokens:number;actual_provider?:string|null;actual_model?:string|null;fallback_reason?:string|null;llm_ms?:number|null;load_ms?:number|null;tokens_per_second?:number|null}
export interface ProviderHealth {provider:string;model:string|null;status:string}
export interface Outcome {turn:Turn;audio:string|null;replayed:boolean}
export interface Ticket {id:string;status:string;created:number}
export interface Metrics {turns:number;complete:number;failed:number;p50_ms:number|null;p95_ms:number|null;audio_seconds:number;estimated_usd:number|null;open_escalations:number}
export async function api<T>(path:string,method='GET',data?:unknown):Promise<T>{
 const response=await fetch('/api'+path,{method,credentials:'same-origin',headers:data===undefined?{}:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data)});
 const result=await response.json();if(!response.ok)throw new Error(typeof result.detail==='string'?result.detail:`Request failed (${response.status})`);return result as T;
}
