import React,{useEffect,useRef,useState} from 'react';
import {api} from '../api.js';

export default function EvaluationDialog({onClose}){
  const d=useRef(null),[report,R]=useState(null),[error,E]=useState('');
  useEffect(()=>{d.current?.showModal();let live=true;api('/evaluation').then(x=>{if(live)R(x)}).catch(e=>{if(live)E(e.message)});return()=>{live=false}},[]);
  const pct=n=>(100*n).toFixed(1)+'%';
  return <dialog ref={d} className="lifecycle-dialog knowledge-dialog" onCancel={e=>{e.preventDefault();onClose()}}>
    <div className="dialog-heading"><h2>Retrieval evaluation</h2><button className="quiet" onClick={onClose} aria-label="Close">×</button></div>
    <p>Built-in synthetic tests; no conversation content or provider calls. This checks retrieval, not factual accuracy of AI answers.</p>
    {error?<p className="error">{error}</p>:!report?<p>Running local fixture tests…</p>:<>
      <p><b>{report.mode}</b> · {report.cases} cases · {report.exact_set_matches} exact-set matches</p>
      <div className="usage-grid"><div>Precision@5<strong>{pct(report.precision_at_5)}</strong></div><div>Recall@5<strong>{pct(report.recall_at_5)}</strong></div><div>MRR<strong>{report.mrr}</strong></div><div>Unrelated false positives<strong>{pct(report.unrelated_false_positive_rate)}</strong></div></div>
      {report.results.map((r,i)=><article key={i}><small>{r.exact_set_match?'Exact match':'Needs improvement'}</small><h3>{r.question}</h3><p>Expected: {r.expected.join(', ')||'none'} · Retrieved: {r.retrieved.join(', ')||'none'}</p></article>)}
    </>}
    <button className="quiet" onClick={onClose}>Close</button>
  </dialog>
}
