import React,{useEffect,useRef,useState} from 'react';
import {api} from '../api.js';

export default function KnowledgeDetails({artifact,onClose,onMessage}) {
  const dialog=useRef(null), [revs,V]=useState([]),[selected,S]=useState(null),[msgs,M]=useState([]),[error,E]=useState(''),[loading,L]=useState(true);
  useEffect(()=>{dialog.current?.showModal()},[]);
  useEffect(()=>{
    let cancelled=false;L(true);
    api(`/artifacts/${artifact.id}/history`).then(rows=>{if(!cancelled){V(rows);S(rows[0]?.revision??null);L(false)}}).catch(e=>{if(!cancelled){E(e.message);L(false)}});
    return ()=>{cancelled=true};
  },[artifact.id]);
  useEffect(()=>{
    if(selected===null)return;
    let cancelled=false;M([]);L(true);E('');
    api(`/artifacts/${artifact.id}/sources?revision=${selected}`).then(rows=>{if(!cancelled){M(rows);L(false)}}).catch(e=>{if(!cancelled){E(e.message);L(false)}});
    return ()=>{cancelled=true};
  },[artifact.id,selected]);
  const revision=revs.find(r=>r.revision===selected),a=revision?.snapshot;
  return <dialog ref={dialog} className="lifecycle-dialog knowledge-dialog" onCancel={e=>{e.preventDefault();onClose()}}>
    <div className="dialog-heading"><div><small>Artifact #{artifact.id}</small><h2>Knowledge history &amp; evidence</h2></div><button className="quiet" onClick={onClose} aria-label="Close">×</button></div>
    {error&&<p className="error" role="alert">{error}</p>}
    <label>Revision<select value={selected??''} onChange={e=>S(Number(e.target.value))}>{revs.map(r=><option key={r.revision} value={r.revision}>v{r.revision} · {r.snapshot.status} · {new Date(r.recorded_at).toLocaleString()}</option>)}</select></label>
    {a&&<section className="revision-view"><small>{a.verification} · {a.status}{a.stale?' · stale':''}</small><h3>{a.problem}</h3><p><b>Cause:</b> {a.cause}</p><p><b>Fix:</b> {a.fix}</p><p><b>Evidence:</b> {a.evidence||'Not recorded'}</p>{a.revalidation_note&&<p><b>Revalidation:</b> {a.revalidation_note}</p>}{a.supersedes_id&&<p>Replaces artifact #{a.supersedes_id}</p>}{a.superseded_by&&<p>Superseded by artifact #{a.superseded_by}</p>}</section>}
    <h3>Source messages</h3>
    {loading?<p>Loading…</p>:msgs.length===0?<p>No message references recorded for this revision. Existing artifacts may predate source citations.</p>:msgs.map(m=><article key={m.id} className="source-message"><small>Message #{m.id} · {m.role}</small><p>{m.content}</p><button className="quiet" onClick={()=>onMessage(m.chat_id,m.id)}>Open message in branch</button></article>)}
    <button className="quiet" onClick={onClose}>Close</button>
  </dialog>
}
