import React,{useEffect,useRef,useState} from 'react';
import {api} from '../api.js';
const roles=['admin','editor','reviewer','viewer'];
const canManage=(actor,target)=>target!=='owner'&&(actor==='owner'||(actor==='admin'&&target!=='admin'));
const invitationState=i=>i.accepted_at?'Accepted':i.revoked_at?'Revoked':new Date(i.expires_at)<=new Date()?'Expired':'Pending';

export default function TeamDialog({workspace,user,onClose,onSelect}){
 const dialog=useRef(null),[name,N]=useState(''),[join,J]=useState(''),[email,E]=useState(''),[role,R]=useState('editor');
 const [members,M]=useState([]),[invites,I]=useState([]),[activity,A]=useState([]),[issued,T]=useState(null);
 const [busy,B]=useState(false),[error,X]=useState(''),[notice,Q]=useState('');
 const manager=['owner','admin'].includes(workspace.role),team=workspace.kind==='team';
 const allowed=roles.filter(r=>canManage(workspace.role,r));
 const load=async()=>{
   const [m,a,i]=await Promise.all([api('/workspaces/'+workspace.id+'/members'),api('/workspaces/'+workspace.id+'/audit'),team&&manager?api('/workspaces/'+workspace.id+'/invites'):Promise.resolve([])]);
   M(m);A(a);I(i);
 };
 useEffect(()=>{dialog.current?.showModal();load().catch(e=>X(e.message))},[workspace.id]);
 const run=async f=>{if(busy)return;B(true);X('');Q('');try{await f()}catch(e){X(e.message)}finally{B(false)}};
 return <dialog ref={dialog} className="lifecycle-dialog team-dialog" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
   <div className="dialog-heading"><div><small>Workspace settings</small><h2>{workspace.name}</h2></div><button className="quiet" disabled={busy} onClick={onClose}>Close</button></div>
   <p className="muted-small">Your role: <b>{workspace.role}</b>. {team?'Everyone in this workspace can read its conversations and merged knowledge.':'Your personal conversations are not shared with teams.'}</p>
   {error&&<p className="error" role="alert">{error}</p>}{notice&&<p className="notice" role="status">{notice}</p>}
   <section className="team-grid">
     <form onSubmit={e=>{e.preventDefault();run(async()=>{const w=await api('/workspaces','POST',{name:name.trim()});await onSelect(w.id)})}}><label>Create team<input required maxLength={100} value={name} onChange={e=>N(e.target.value)} placeholder="Engineering"/></label><button disabled={busy||!name.trim()}>Create team</button></form>
     <form onSubmit={e=>{e.preventDefault();run(async()=>{const w=await api('/workspaces/accept','POST',{token:join.trim()});await onSelect(w.id)})}}><label>Join with invitation code<input required autoComplete="off" value={join} maxLength={200} onChange={e=>J(e.target.value)}/></label><button disabled={busy||!join.trim()}>Join team</button></form>
   </section>
   <h3>Members ({members.length})</h3>
   {members.map(m=><div key={m.id} className="member-row"><span>{m.email}<small> · #{m.id}</small></span>{team&&manager&&m.id!==user.id&&canManage(workspace.role,m.role)?<>
     <select aria-label={'Role for '+m.email} value={m.role} disabled={busy} onChange={e=>{const next=e.target.value;run(async()=>{await api('/workspaces/'+workspace.id+'/members/'+m.id,'PATCH',{role:next});await load();Q('Role changed.')})}}>{allowed.map(r=><option key={r} value={r}>{r}</option>)}</select>
     <button className="quiet" disabled={busy} onClick={()=>{if(confirm('Remove '+m.email+' from this team?'))run(async()=>{await api('/workspaces/'+workspace.id+'/members/'+m.id,'DELETE');await load();Q('Member removed.')})}}>Remove</button>
   </>:<span className="job-status">{m.role}</span>}</div>)}
   {team&&manager&&<>
     <h3>Invite a member</h3>
     <form className="invite-form" onSubmit={e=>{e.preventDefault();run(async()=>{const v=await api('/workspaces/'+workspace.id+'/invites','POST',{email:email.trim(),role});T(v);E('');await load()})}}>
       <label>Email address<input type="email" required maxLength={254} value={email} onChange={e=>E(e.target.value)}/></label>
       <label>Role<select value={role} onChange={e=>R(e.target.value)}>{allowed.map(r=><option key={r} value={r}>{r}</option>)}</select></label>
       <button disabled={busy||!email.trim()}>Create invite</button>
     </form>
     {issued&&<article className="invite-result"><b>Invitation for {issued.email}</b><p>Copy this one-time code and send it privately to the intended person. Expires in 48 hours. The app does not send email.</p><input aria-label="Invitation code" readOnly value={issued.token}/><button className="quiet" onClick={()=>navigator.clipboard.writeText(issued.token).then(()=>Q('Invitation code copied.')).catch(()=>Q('Select and copy the displayed code.'))}>Copy code</button></article>}
     <h4>Invitations</h4>{invites.length===0?<p className="muted-small">No invitations.</p>:invites.map(i=><div className="member-row" key={i.id}><span>{i.email} · {i.role}</span><span>{invitationState(i)}</span>{invitationState(i)==='Pending'&&canManage(workspace.role,i.role)&&<button className="quiet" disabled={busy} onClick={()=>run(async()=>{await api('/workspaces/'+workspace.id+'/invites/'+i.id+'/revoke','POST');if(issued?.id===i.id)T(null);await load()})}>Revoke</button>}</div>)}
   </>}
   <div className="dialog-heading"><h3>Recent workspace activity</h3><button className="quiet" disabled={busy} onClick={()=>run(load)}>Refresh</button></div>
   {activity.length===0?<p className="muted-small">No recorded activity.</p>:<div className="activity-log">{activity.map(a=><article key={a.id}><b>{a.action.replaceAll('.',' · ')}</b><small> {a.target_type} #{a.target_id} · {members.find(m=>m.id===a.actor_id)?.email||('User #'+(a.actor_id??'unknown'))} · {new Date(a.created_at).toLocaleString()}</small>{a.detail?.reviewed_revision&&<p>Reviewed revision {a.detail.reviewed_revision} → revision {a.detail.result_revision}</p>}</article>)}</div>}
 </dialog>
}
