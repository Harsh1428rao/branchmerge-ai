import React, {useEffect,useRef,useState} from 'react';

export default function LifecycleDialog({plan, busy, error, onClose, onArchive, onDelete, archived}) {
  const modal=useRef(null);
  const [confirmed,setConfirmed]=useState(false);
  useEffect(()=>{
    modal.current?.showModal();
  },[]);
  return <dialog ref={modal} className="lifecycle-dialog" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <div className="dialog-heading"><div><small>Conversation management</small><h2>{plan.title}</h2></div><button className="quiet" disabled={busy} onClick={onClose} aria-label="Close">×</button></div>
    <p>This change affects the selected conversation and its descendants.</p>
    <div className="impact-grid">
      <div><strong>{plan.conversation_count}</strong><span>Conversations</span></div>
      <div><strong>{plan.message_count}</strong><span>Stored messages</span></div>
      <div><strong>{plan.artifact_count}</strong><span>Knowledge artifacts</span></div>
    </div>
    {!!plan.active_job_count&&<p className="error">{plan.active_job_count} active background job(s) will be cancelled by archive or removed by deletion.</p>}
    <ul className="impact-tree">{plan.conversations.map(c=><li key={c.id} style={{paddingLeft:12+c.depth*14}}>{c.depth?'↳ ':''}{c.title} <small>#{c.id}</small></li>)}</ul>
    {!archived&&<div className="archive-option"><h3>Archive instead</h3><p>Hide this conversation tree without deleting any data. Knowledge already merged into an active parent remains available.</p><button disabled={busy} onClick={onArchive}>Archive conversation tree</button></div>}
    <div className="danger-zone"><h3>Delete permanently</h3><p>Removes the conversations, their stored messages and associated artifacts. {plan.external_artifact_count>0&&`${plan.external_artifact_count} artifact(s) will also be removed from a surviving parent. `}Earlier answers in surviving chats are not rewritten.</p>
      <label className="confirm"><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/> I understand this cannot be undone.</label>
      <button className="danger" disabled={busy||!confirmed} onClick={()=>onDelete(plan.token)}>Delete {plan.conversation_count===1?'conversation':'conversation tree'}</button>
    </div>
    <button className="quiet cancel-button" disabled={busy} onClick={onClose}>Cancel</button>
  {error&&<p className="error" role="alert">{error}</p>}</dialog>
}
