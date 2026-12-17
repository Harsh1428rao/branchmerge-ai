import React,{useEffect,useRef,useState} from 'react';
import {api} from '../api.js';
const active=j=>['queued','running'].includes(j.status);
const seconds=n=>n===null||n===undefined?'—':Number(n).toFixed(1)+'s';
export default function JobsDialog({onClose,onOpen,userId,role}) {
  const dialog=useRef(null),[rows,R]=useState([]),[stats,S]=useState(null),[err,E]=useState(''),[busy,B]=useState(false);
  useEffect(()=>{dialog.current?.showModal()},[]);
  useEffect(()=>{
    let stopped=false,timer;
    const refresh=async()=>{
      try{const [j,p]=await Promise.all([api('/jobs'),api('/performance')]);if(!stopped){R(j);S(p);E('')}}
      catch(e){if(!stopped)E(e.message)}
      finally{if(!stopped)timer=setTimeout(refresh,3000)}
    };
    refresh();return()=>{stopped=true;clearTimeout(timer)};
  },[]);
  const cancel=async job=>{
    B(true);try{const updated=await api('/jobs/'+job.id+'/cancel','POST');R(old=>old.map(j=>j.id===job.id?{...j,...updated}:j))}
    catch(e){E(e.message)}finally{B(false)}
  };
  return <dialog className="lifecycle-dialog knowledge-dialog jobs-dialog" ref={dialog} onCancel={e=>{e.preventDefault();onClose()}}>
    <div className="dialog-heading"><h2>Background jobs &amp; limits</h2><button className="quiet" onClick={onClose} aria-label="Close">×</button></div>
    {stats&&<>
      <h3>Today's workspace limits (UTC)</h3>
      <div className="usage-grid">
        <div>Requests<strong>{stats.quota.today.requests} / {stats.quota.limits.requests_per_day}</strong></div>
        <div>Requests this minute<strong>{stats.quota.today.minute_requests} / {stats.quota.limits.requests_per_minute}</strong></div>
        <div>Reported tokens<strong>{Number(stats.quota.today.reported_tokens).toLocaleString()} / {Number(stats.quota.limits.reported_tokens_per_day).toLocaleString()}</strong></div>
        <div>Unknown token totals<strong>{stats.quota.today.unknown_usage}</strong></div>
      </div>
      <p className="muted-small">Token limit is a soft admission threshold based on reported usage, not a billing cap. Queue slots: {stats.quota.limits.active_jobs} active per workspace.</p>
      <h3>Queue performance</h3>
      {stats.jobs.length===0?<p>No jobs yet.</p>:<div className="job-metrics">{stats.jobs.map(j=><article key={j.status}><b>{j.status}: {j.n}</b><p>Average wait {seconds(j.avg_wait_seconds)} · run {seconds(j.avg_run_seconds)}</p></article>)}</div>}
    </>}
    {err&&<p className="error" role="alert">{err}</p>}
    <h3>Recent background jobs</h3>
    {rows.length===0?<p>No background generations yet.</p>:rows.map(j=><article key={j.id}>
      <div className="job-heading"><b>{j.title}</b><span className={'job-status '+j.status}>{j.status}</span></div>
      <p className="job-question">{j.question}</p>
      <p className="muted-small">Requested: {j.model_profile||"default"}{j.allow_fallback?" · fallback allowed":""}{j.actual_model?" · Used: "+j.actual_provider+" / "+j.actual_model:""}{j.attempt_count>1?" · fallback used":""}</p><small>{new Date(j.created_at).toLocaleString()}{j.error?' · '+j.error:''}</small>
      <div className="job-actions"><button className="quiet" disabled={busy} onClick={()=>onOpen(j.chat_id)}>Open conversation</button>{active(j)&&(['owner','admin'].includes(role)||(role==='editor'&&j.requested_by===userId))&&<button className="quiet" disabled={busy} onClick={()=>cancel(j)}>Cancel job</button>}</div>
    </article>)}
    <button className="quiet" onClick={onClose}>Close</button>
  </dialog>
}
