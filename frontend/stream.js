import {API,errorMessage,sessionExpired,workspaceHeaders} from './api.js';
export async function stream(path,body,signal,onEvent){
 const r=await fetch(API+path,{method:'POST',credentials:'include',cache:'no-store',headers:{'Content-Type':'application/json',...workspaceHeaders()},body:body?JSON.stringify(body):undefined,signal});
 if(!r.ok){if(r.status===401) sessionExpired();throw Error(await errorMessage(r));}
 const requestId=r.headers.get('X-Request-ID');
 const correlation=requestId?' (Request ID: '+requestId+')':'';
 const reader=r.body.getReader(),decoder=new TextDecoder();let buffer='',done=false;
 try{while(true){const x=await reader.read();if(x.done)break;buffer+=decoder.decode(x.value,{stream:true});let i;while((i=buffer.indexOf('\n\n'))>=0){const frame=buffer.slice(0,i);buffer=buffer.slice(i+2);if(!frame.startsWith('data: '))continue;const e=JSON.parse(frame.slice(6));if(e.type==='error')throw Error(e.message+correlation);onEvent(e);if(e.type==='done')done=true;}}if(!done)throw Error('Stream ended before confirmation. Refresh the conversation.'+correlation);}finally{await reader.cancel().catch(()=>{});reader.releaseLock();}
}
