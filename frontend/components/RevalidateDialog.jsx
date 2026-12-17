import React,{useEffect,useRef,useState} from 'react';

export default function RevalidateDialog({artifact,busy,error,onClose,onSave}) {
  const modal=useRef(null),[note,N]=useState(''),[verification,V]=useState('unverified');
  useEffect(()=>{modal.current?.showModal()},[]);
  return <dialog ref={modal} className="lifecycle-dialog" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <div className="dialog-heading"><div><small>Restore knowledge · Artifact #{artifact.id}</small><h2>{artifact.problem}</h2></div><button className="quiet" disabled={busy} onClick={onClose} aria-label="Close">×</button></div>
    <p><strong>Existing fix:</strong> {artifact.fix}</p>
    <p>Explain why this knowledge is relevant again. Choose Verified only if you've actually confirmed the fix; this is your confirmation, not an independent test by the AI.</p>
    <label>Revalidation evidence or reason<textarea value={note} maxLength={2000} onChange={e=>N(e.target.value)} rows={4} disabled={busy}/></label>
    <label>Verification<select value={verification} onChange={e=>V(e.target.value)} disabled={busy}><option value="unverified">Unverified — historical or untested</option><option value="partially_verified">Partially verified</option><option value="verified">Verified — retested by me</option></select></label>
    <div className="dialog-actions"><button className="quiet" disabled={busy} onClick={onClose}>Cancel</button><button disabled={busy||!note.trim()} onClick={()=>onSave({note:note.trim(),verification,expected_revision:artifact.revision})}>Restore to memory</button></div>
  {error&&<p className="error" role="alert">{error}</p>}</dialog>
}
