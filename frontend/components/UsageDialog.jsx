import React,{useEffect,useRef,useState} from 'react';
import {api} from '../api.js';
export default function UsageDialog({chatId,onClose}) {
  const dialog=useRef(null),[scope,S]=useState(chatId?'chat':'workspace'),[rows,R]=useState([]),[error,E]=useState(''),[loading,L]=useState(true);
  useEffect(()=>{dialog.current?.showModal()},[]);
  useEffect(()=>{let cancelled=false;L(true);E('');api(scope==='chat'?`/chats/${chatId}/usage`:'/usage').then(v=>{if(!cancelled){R(v);L(false)}}).catch(e=>{if(!cancelled){E(e.message);L(false)}});return()=>{cancelled=true}},[scope,chatId]);
  const n=x=>x===null||x===undefined?'—':Number(x).toLocaleString();
  return <dialog ref={dialog} className="lifecycle-dialog knowledge-dialog" onCancel={e=>{e.preventDefault();onClose()}}>
    <div className="dialog-heading"><h2>API usage</h2><button className="quiet" onClick={onClose} aria-label="Close">×</button></div>
    <label>Scope<select value={scope} onChange={e=>S(e.target.value)}>{chatId&&<option value="chat">Current conversation</option>}<option value="workspace">All saved conversations</option></select></label>
    <p>Completed, saved requests since v0.4.0. Provider-reported token counts and optional price estimates; not an invoice.</p>
    {error&&<p className="error">{error}</p>}
    {loading?<p>Loading…</p>:rows.length===0?<p>No recorded provider usage yet.</p>:rows.map(r=><article key={r.provider+'/'+r.model}><small>{r.provider}</small><h3>{r.model}</h3><div className="usage-grid"><div>Requests<strong>{n(r.requests)}</strong></div><div>Input tokens<strong>{n(r.prompt_tokens)}</strong></div><div>Output tokens<strong>{n(r.completion_tokens)}</strong></div><div>Total tokens<strong>{n(r.total_tokens)}</strong></div></div><p>Mean generation latency: {r.avg_latency_ms==null?"—":Math.round(Number(r.avg_latency_ms))+" ms"} ({n(r.latency_samples)} samples) · Successful fallbacks: {n(r.fallback_requests)} · Mean input bytes: {r.avg_input_bytes==null?"—":Math.round(Number(r.avg_input_bytes)).toLocaleString()}</p><p>{n(r.measured_requests)} of {n(r.requests)} requests have a reported total.</p><p><b>Estimated cost:</b> {r.estimated_usd===null?'Not configured or unavailable':`$${Number(r.estimated_usd).toFixed(6)} USD`} ({n(r.priced_requests)} priced requests)</p></article>)}
    <button className="quiet" onClick={onClose}>Close</button>
  </dialog>
}
