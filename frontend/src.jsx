import React,{useState,useEffect,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {API,api,errorMessage,sessionExpired,workspaceHeaders,setActiveWorkspace} from './api.js';
import {stream} from './stream.js';
import Message from './components/Message.jsx';
import LifecycleDialog from './components/LifecycleDialog.jsx';
import RevalidateDialog from './components/RevalidateDialog.jsx';
import KnowledgeDetails from './components/KnowledgeDetails.jsx';
import UsageDialog from './components/UsageDialog.jsx';
import EvaluationDialog from './components/EvaluationDialog.jsx';
import AuthGate from './components/AuthGate.jsx';
import PasswordDialog from './components/PasswordDialog.jsx';
import JobsDialog from './components/JobsDialog.jsx';
import TeamDialog from './components/TeamDialog.jsx';
import './style.css';

function GraphNode({node,chats,select,busy}) {
  return <div className="graphnode"><button disabled={busy} onClick={()=>select(node.id)}>{node.title} #{node.id}</button>{chats.filter(c=>c.parent_id===node.id).map(c=><GraphNode key={c.id} node={c} chats={chats} select={select} busy={busy}/>)}</div>;
}

function App({user,onLogout,workspace,workspaces,onSelect}){
  const canWrite=['owner','admin','editor'].includes(workspace.role),canReview=['owner','admin','reviewer'].includes(workspace.role),canManage=['owner','admin'].includes(workspace.role);
  const [showTeam,ST]=useState(false),[showPassword,SP]=useState(false);
  const [showEvaluation,EV]=useState(false),[models,Models]=useState(null),[modelProfile,MP]=useState('default'),[fallback,FB]=useState(false),[context,CTX]=useState(null);
  const modelOptions={model_profile:modelProfile,allow_fallback:fallback};
  const controller=useRef(null),running=useRef(false),requestRef=useRef(null),loadedJob=useRef(null);
  const [job,J]=useState(null),[showJobs,JB]=useState(false);
  const [live,L]=useState(null),[query,Q]=useState(''),[matches,M]=useState(null),[graph,G]=useState(false);
  const [health,H]=useState(null),[chats,C]=useState([]),[data,D]=useState(null),[input,I]=useState('');
  const [draft,S]=useState(null),[busy,B]=useState(false),[err,E]=useState(''),[sources,R]=useState([]);
  const [archiveView,A]=useState(false),[deletion,Del]=useState(null),[revalidation,Rev]=useState(null),[notice,N]=useState('');
  const [knowledgeDetails,K]=useState(null),[draftMessages,DM]=useState([]),[showUsage,U]=useState(false),[conflicts,CF]=useState(null),[messageFocus,MF]=useState(null);
  const id=data?.chat.id, archived=!!data?.chat.archived_at;
  const activeJob=job?.chat_id===id&&['queued','running'].includes(job?.status);
  const refresh=async()=>{C(await api('/chats?include_archived=true'));M(null)};
  const open=async cid=>{const next=await api('/chats/'+cid);D(next);J(null);A(!!next.chat.archived_at);S(null);R([]);Del(null);Rev(null);K(null);CF(null);DM([]);I('')};
  const run=async f=>{if(running.current)return;running.current=true;B(true);E('');N('');try{await f()}catch(e){E(e.message)}finally{running.current=false;B(false)}};
  useEffect(()=>{run(refresh);api('/health').then(H).catch(()=>H(null));api('/models').then(Models).catch(()=>Models(null));return ()=>controller.current?.abort()},[]);
  useEffect(()=>{
    if(workspace.kind!=='team')return;
    let stopped=false,timer;
    const sync=async()=>{try{if(!running.current){const rows=await api('/chats?include_archived=true');if(!stopped&&!running.current)C(rows)}}catch{}finally{if(!stopped)timer=setTimeout(sync,6000)}};
    timer=setTimeout(sync,6000);return()=>{stopped=true;clearTimeout(timer)}
  },[workspace.id]);
  useEffect(()=>{if(messageFocus!==null){const el=document.getElementById('message-'+messageFocus);if(el){el.scrollIntoView({block:'center',behavior:'smooth'});el.focus();MF(null)}}},[data,messageFocus]);
  useEffect(()=>{
    if(!id)return;
    let stopped=false,timer;
    const refreshJobs=async()=>{
      try{const rows=await api('/jobs?chat_id='+id);if(!stopped)J(rows[0]||null)}
      catch(e){if(!stopped&&e.status!==404)console.warn('Job polling unavailable')}
      finally{if(!stopped)timer=setTimeout(refreshJobs,2500)}
    };
    refreshJobs();return()=>{stopped=true;clearTimeout(timer)};
  },[id]);
  useEffect(()=>{
    if(!data||busy||job?.chat_id!==id||job?.status!=='succeeded'||loadedJob.current===job.id)return;
    if(data.messages.some(m=>m.id===job.assistant_message_id))return;
    loadedJob.current=job.id;
    run(async()=>{const next=await api('/chats/'+id);D(next);R(next.artifacts.filter(a=>job.source_ids.includes(a.id)));N('Background response saved.'+(job.actual_model?' '+job.actual_provider+' / '+job.actual_model+(job.attempt_count>1?' · fallback used':''):''))});
  },[id,job,busy,data]);
  const queue=()=>run(async()=>{
    const question=input.trim();if(!canWrite||!id||!question||archived||activeJob)return;
    // Keep the same request ID on an uncertain network error, preventing duplicate submission.
    if(requestRef.current?.chat!==id||requestRef.current?.question!==question||requestRef.current?.profile!==modelProfile||requestRef.current?.fallback!==fallback)
      requestRef.current={chat:id,question,profile:modelProfile,fallback,key:crypto.randomUUID()};
    const next=await api('/chats/'+id+'/jobs','POST',{content:question,request_id:requestRef.current.key,...modelOptions});
    J(next);I('');requestRef.current=null;N('Background job submitted. You can navigate away.');
  });
  const cancelCurrent=()=>run(async()=>{J(await api('/jobs/'+job.id+'/cancel','POST'));N('Cancellation requested; completed responses may already be saved.')});
  const fields=['problem','cause','fix','evidence'];
  const startDraft=async a=>{const branch=await api('/chats/'+a.branch_id);DM(branch.messages.filter(m=>m.chat_id===a.branch_id));S(a)};
  const openSource=(cid,mid)=>run(async()=>{await open(cid);MF(mid)});
  const persistDraft=async()=>{
    const body=Object.fromEntries([...fields,'verification','source_message_ids'].map(k=>[k,draft[k]]));
    body.expected_revision=draft.revision;
    const updated=await api('/artifacts/'+draft.id,'PUT',body);S(updated);return updated;
  };
  const saveAndMerge=()=>run(async()=>{
    const updated=canWrite?await persistDraft():draft;
    await api(`/artifacts/${draft.id}/merge`,'POST',{expected_revision:updated.revision});await open(id);
    N(updated.supersedes_id?'Replacement merged; previous knowledge superseded.':'Knowledge merged.');
  });
  const saveDraft=()=>run(async()=>{const updated=await persistDraft();N('Draft saved · revision '+updated.revision)});
  const visible=chats.filter(c=>!!c.archived_at===archiveView);
  const roots=visible.filter(c=>!visible.some(p=>p.id===c.parent_id));
  const tree=(nodes,depth=0)=>nodes.map(c=><React.Fragment key={c.id}><button disabled={busy} style={{paddingLeft:12+depth*16}} className={id===c.id?'active':'nav'} onClick={()=>run(()=>open(c.id))}>{depth?'↳ ':'◉ '}{c.title} <span className="chat-id">#{c.id}</span></button>{tree(visible.filter(x=>x.parent_id===c.id),depth+1)}</React.Fragment>);
  const generate=async(regen=false)=>{
    const question=input.trim();
    if(!canWrite||running.current||archived||activeJob||!id||(!regen&&!question))return;
    running.current=true;const ac=new AbortController();controller.current=ac;L({question:regen?'':question,text:''});B(true);E('');N('');
    try{await stream(`/chats/${id}/${regen?'regenerate':'stream'}`,regen?modelOptions:{content:question,...modelOptions},ac.signal,e=>{
      if(e.type==='sources'){R(e.artifacts);CTX(e.context?{...e.context,chatId:id}:null)}
      if(e.type==='delta')L(old=>({...old,text:old.text+e.text}));
      if(e.type==='done'){D(old=>({...old,messages:e.messages}));if(!regen)I('');if(e.model)N(e.model.provider+' / '+e.model.model+' · '+e.model.elapsed_ms+' ms'+(e.model.attempts>1?' · fallback used':''))}
    })}catch(e){E(e.name==='AbortError'?'Generation stopped. Reloaded saved conversation; a completed response may still be present.':e.message);try{const next=await api('/chats/'+id);D(next);S(null);R([])}catch{/* retain local view */}}
    finally{controller.current=null;L(null);running.current=false;B(false)}
  };
  const download=async format=>{
    const r=await fetch(`${API}/chats/${id}/export?format=${format}`,{credentials:'include',cache:'no-store',headers:workspaceHeaders()});if(!r.ok){if(r.status===401)sessionExpired();throw Error(await errorMessage(r));}
    const url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download=`conversation-${id}.${format}`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
  };
  const focusArtifact=n=>{const el=document.getElementById('artifact-'+n);if(el){el.scrollIntoView({behavior:'smooth',block:'center'});el.focus()}else E('Artifact #'+n+' is not visible in this conversation.')};
  const onArchive=()=>run(async()=>{await api(`/chats/${id}/archive`,'POST');await refresh();await open(id);N('Conversation tree archived. You can restore it anytime.')});
  const onDelete=token=>run(async()=>{await api(`/chats/${id}/delete-tree`,'POST',{token});Del(null);D(null);S(null);R([]);I('');await refresh();N('Conversation tree permanently deleted.')});
  const onRestore=()=>run(async()=>{if(!confirm('Restore this conversation and all its descendants?'))return;await api(`/chats/${id}/restore`,'POST');await refresh();await open(id);N('Conversation tree restored.')});
  const onRevalidate=values=>run(async()=>{await api(`/artifacts/${revalidation.id}/revalidate`,'POST',values);await open(id);N('Knowledge restored to memory.')});
  return <div className="layout">
    <aside><h2>⑂ BranchMerge</h2>
      <div className="account-panel"><small>{workspace.kind==='team'?'TEAM WORKSPACE':'PRIVATE WORKSPACE'} · {workspace.role.toUpperCase()}</small><label className="workspace-label">Workspace<select aria-label="Select workspace" disabled={busy} value={workspace.id} onChange={e=>{const wid=Number(e.target.value);run(()=>onSelect(wid))}}>{workspaces.map(w=><option key={w.id} value={w.id}>{w.name} · {w.role}</option>)}</select></label><button className="quiet" disabled={busy} onClick={()=>ST(true)}>Team &amp; workspaces</button><strong title={user.email}>{user.email}</strong><button className="quiet" disabled={busy} onClick={()=>SP(true)}>Change password</button><button className="quiet" onClick={()=>run(onLogout)} disabled={busy}>Sign out</button></div>
      <button disabled={busy||!canWrite} onClick={()=>run(async()=>{const title=prompt('Conversation title');if(title===null)return;const c=await api('/chats','POST',{title:title.trim()||'New conversation'});await refresh();await open(c.id)})}>+ New conversation</button>
      <button className="nav" disabled={busy} onClick={()=>U(true)}>API usage</button><button className="nav" disabled={busy} onClick={()=>EV(true)}>Retrieval evaluation</button><button className="nav" disabled={busy} onClick={()=>JB(true)}>Background jobs &amp; limits</button><small className="provider">{health?`${health.provider} · ${health.demo?'Demo':health.model} · ${health.retrieval}`:'Backend status unavailable'}</small>
      <div className="view-tabs"><button className={!archiveView?'current':''} disabled={busy} onClick={()=>{A(false);M(null)}}>Active</button><button className={archiveView?'current':''} disabled={busy} onClick={()=>{A(true);M(null)}}>Archived ({chats.filter(c=>c.archived_at).length})</button></div>
      <form className="search-form" onSubmit={e=>{e.preventDefault();run(async()=>M(query.trim()?await api('/search?include_archived=true&q='+encodeURIComponent(query)):null))}}><input placeholder="Search conversations" value={query} onChange={e=>Q(e.target.value)}/><button disabled={busy}>Search</button></form>
      {matches!==null&&<button className="nav" disabled={busy} onClick={()=>{M(null);Q('')}}>Clear search</button>}
      {matches!==null?matches.filter(c=>!!c.archived_at===archiveView).map(c=><button key={c.id} className="nav" disabled={busy} onClick={()=>run(()=>open(c.id))}>{c.title} #{c.id}</button>):tree(roots)}
      {visible.length===0&&<p className="sidebar-muted">No {archiveView?'archived':'active'} conversations.</p>}
      <button className="nav" onClick={()=>G(!graph)}>{graph?'Hide':'Show'} branch graph</button>
      {graph&&<div className="branchgraph">{roots.map(c=><GraphNode key={c.id} node={c} chats={visible} select={n=>run(()=>open(n))} busy={busy}/>)}</div>}
    </aside>
    <main>
      <header><div><small>{archived?'ARCHIVED · ':''}{data?.chat.parent_id?'BRANCH':'MAIN CONVERSATION'}</small><h2>{data?.chat.title||'Think in parallel.'}</h2></div>
        {canWrite&&data?.chat.parent_id&&!archived&&<button disabled={busy||activeJob} onClick={()=>run(async()=>startDraft(await api(`/chats/${id}/summarize`,'POST',modelOptions)))}>Generate summary</button>}
      </header>
      {data&&<div className="toolbar">
        <button className="quiet" disabled={busy} onClick={()=>run(async()=>{const next=await api('/chats/'+id);D(next);R([]);await refresh();N(draft?'Conversation reloaded; your draft remains open. Save will check its revision.':'Conversation reloaded.')})}>Reload conversation</button>
        {archived?(canManage&&<button disabled={busy} onClick={onRestore}>Restore tree</button>):canWrite&&<>
          <button disabled={busy} onClick={()=>run(async()=>{const title=prompt('New title',data.chat.title);if(title?.trim()){await api(`/chats/${id}`,'PATCH',{title:title.trim()});await refresh();await open(id)}})}>Rename</button>
          <button disabled={busy||activeJob} onClick={()=>generate(true)}>Regenerate latest</button>
        </>}
        {canManage&&<button className="quiet" disabled={busy} onClick={()=>run(async()=>Del(await api(`/chats/${id}/delete-impact`)))}>{archived?'Delete…':'Archive / Delete…'}</button>}
        <button disabled={busy} onClick={()=>run(()=>download('json'))}>Export JSON</button><button disabled={busy} onClick={()=>run(()=>download('md'))}>Export Markdown</button>
      </div>}
      {err&&<p className="error" role="alert">{err}</p>}{notice&&<p className="notice" role="status">{notice}</p>}
      {!data?<p className="welcome">Create a conversation to begin. Fork a message, resolve a side question, and merge the useful knowledge.</p>:<>
        {archived&&<div className="archive-banner">Archived conversation — read-only. Restore the tree to continue chatting.</div>}
        <section className="messages">{data.messages.map(m=><article key={m.id} id={'message-'+m.id} tabIndex={-1}><small>Message #{m.id} · {m.role}{m.author_id?' · user #'+m.author_id:''} {m.chat_id!==id?' · inherited':''}</small><button className="link" onClick={()=>navigator.clipboard.writeText(m.content).catch(e=>E(e.message))}>Copy</button><Message content={m.content} onArtifact={focusArtifact}/>
          {canWrite&&!archived&&<button disabled={busy} className="link" onClick={()=>run(async()=>{const title=prompt('Branch title');if(title===null)return;const b=await api(`/chats/${id}/fork`,'POST',{message_id:m.id,title:title.trim()||'Side question'});await refresh();await open(b.id)})}>⑂ Fork here</button>}
        </article>)}
        {live&&<>{live.question&&<article><small>user · pending</small><p>{live.question}</p></article>}<article><small>assistant · streaming</small><Message content={live.text||'Waiting for model…'} onArtifact={focusArtifact}/></article></>}
        {job?.chat_id===id&&job.status!=='succeeded'&&<article className="background-card"><div className="job-heading"><b>Background generation</b><span className={'job-status '+job.status}>{job.status}</span></div><p>{job.question}</p>{job.actual_model&&<p className="muted-small">{job.actual_provider} / {job.actual_model}</p>}{job.error&&<p className="muted-small">{job.error}</p>}{activeJob?(canManage||(canWrite&&job.requested_by===user.id))&&<button className="quiet" disabled={busy} onClick={cancelCurrent}>Cancel job</button>:canWrite&&!archived&&<button className="quiet" disabled={busy} onClick={()=>I(job.question)}>Reuse question</button>}</article>}
        {busy&&!live&&<p>Working…</p>}</section>
        {canWrite&&!archived&&models&&<div className="model-controls"><label>Model<select disabled={busy||activeJob} value={modelProfile} onChange={e=>MP(e.target.value)}>{!models.profiles.some(p=>p.id==='default')&&<option value="default">Default (not configured)</option>}{models.profiles.map(p=><option key={p.id} value={p.id}>{p.id==='default'?'Default · ':p.provider+' · '}{p.model}</option>)}</select></label>{!models.demo&&new Set(models.profiles.map(p=>p.provider)).size>1&&<label className="fallback-control"><input type="checkbox" checked={fallback} disabled={busy||activeJob} onChange={e=>FB(e.target.checked)}/>Allow fallback to another provider if temporarily unavailable</label>}</div>}
        {context?.chatId===id&&<p className="context-detail">Last prompt: {context.input_bytes.toLocaleString()} / {context.budget_bytes.toLocaleString()} bytes · {context.included_artifacts}/{context.retrieved_artifacts} retrieved artifacts included · {context.full_history_messages} full messages · {context.excerpt_messages} excerpts · {context.omitted_history_messages} omitted</p>}
        {canWrite&&!archived&&<form onSubmit={e=>{e.preventDefault();if(!busy)generate()}}><textarea value={input} onChange={e=>I(e.target.value)} placeholder="Ask anything…" disabled={busy}/><button disabled={busy||activeJob||!input.trim()}>Send ↑</button><button type="button" className="quiet" disabled={busy||activeJob||!input.trim()} onClick={queue}>Run in background</button>{live&&<button type="button" onClick={()=>controller.current?.abort()}>Stop</button>}</form>}
      </>}
    </main>
    <section className="knowledge"><h3>Knowledge inspector</h3>
      {data?.chat.parent_id&&<button disabled={busy} onClick={()=>run(()=>open(data.chat.parent_id))}>← Parent conversation</button>}
      {draft?<><h4>{draft.supersedes_id?`Replace artifact #${draft.supersedes_id}`:'Review merge draft'} · v{draft.revision}</h4>
        {draft.supersedes_id&&<p className="archive-banner">The previous resolution stays active until this replacement is approved. Add fresh evidence and select verification.</p>}
        {fields.map(k=><label key={k}>{k}<textarea value={draft[k]} disabled={busy||!canWrite} onChange={e=>S({...draft,[k]:e.target.value})}/></label>)}
        <label>Verification<select disabled={busy||!canWrite} value={draft.verification} onChange={e=>S({...draft,verification:e.target.value})}>{['unverified','partially_verified','verified'].map(x=><option key={x}>{x}</option>)}</select></label>
        <h4>Evidence messages ({draft.source_message_ids?.length??0}/12)</h4><p className="muted-small">Select the exact branch messages that support the summary.</p>
        <div className="source-picker">{draftMessages.map(m=>{const checked=(draft.source_message_ids||[]).includes(m.id);return <label key={m.id} className="source-choice"><input type="checkbox" checked={checked} disabled={busy||!canWrite||(!checked&&(draft.source_message_ids||[]).length>=12)} onChange={e=>S({...draft,source_message_ids:e.target.checked?[...(draft.source_message_ids||[]),m.id]:(draft.source_message_ids||[]).filter(n=>n!==m.id)})}/><span><b>#{m.id} · {m.role}</b> {m.content.slice(0,220)}{m.content.length>220?'…':''}</span></label>})}</div>
        {canWrite&&<button className="quiet" disabled={busy||archived} onClick={saveDraft}>Save draft</button>}{canReview&&<button disabled={busy||archived||(!!draft.supersedes_id&&!draft.evidence.trim())} onClick={saveAndMerge}>{canWrite?'Save & merge':'Approve saved revision & merge'}</button>}
        {canReview&&<button disabled={busy||archived} onClick={()=>run(async()=>{await api(`/artifacts/${draft.id}/reject`,'POST',{expected_revision:draft.revision});await open(id)})}>Reject</button>}<button disabled={busy} onClick={()=>run(()=>open(id))}>Close</button>
      </>:<><p>Only merged, non-stale knowledge is retrieved.</p>
        {data&&<button className="quiet" disabled={busy} onClick={()=>run(async()=>CF(await api(`/chats/${id}/conflicts`)))}>Review possible conflicts</button>}
        {conflicts!==null&&<div className="conflict-box"><b>{conflicts.length} possible conflict pair(s)</b>{conflicts.map(p=><p key={p.first_id+'-'+p.second_id}><button className="citation" onClick={()=>focusArtifact(p.first_id)}>#{p.first_id}</button><button className="citation" onClick={()=>focusArtifact(p.second_id)}>#{p.second_id}</button> {p.reason}</p>)}</div>}
        {sources.length>0&&<p>Retrieved: {sources.map(a=><button key={a.id} className="citation" onClick={()=>focusArtifact(a.id)}>#{a.id}</button>)}</p>}
        {data?.artifacts.map(a=>{
          const parentArchived=!!chats.find(c=>c.id===a.parent_id)?.archived_at;
          const sourceArchived=!!chats.find(c=>c.id===a.branch_id)?.archived_at;
          return <article key={a.id} id={'artifact-'+a.id} tabIndex={-1}><small>#{a.id} · v{a.revision} · {a.status} · {a.verification}{a.conflict?' · possible conflict':''}{a.stale?' · stale':''}</small><h4>{a.problem}</h4>{(a.created_by||a.reviewed_by)&&<small>{a.created_by?'Draft by #'+a.created_by:''}{a.reviewed_by?' · Last reviewed by #'+a.reviewed_by:''}</small>}<p><b>Cause:</b> {a.cause}</p><p><b>Fix:</b> {a.fix}</p><p><b>Evidence:</b> {a.evidence}</p>{a.revalidation_note&&<p className="revalidated"><b>Revalidation:</b> {a.revalidation_note}<br/><small>{new Date(a.revalidated_at).toLocaleString()}</small></p>}
          {a.supersedes_id&&<p>Replaces <button className="citation" onClick={()=>focusArtifact(a.supersedes_id)}>#{a.supersedes_id}</button></p>}
          {a.superseded_by&&<p>Superseded by <button className="citation" onClick={()=>focusArtifact(a.superseded_by)}>#{a.superseded_by}</button></p>}
          <button disabled={busy} className="quiet" onClick={()=>K(a)}>History &amp; sources ({a.source_message_ids?.length??0})</button>
          {canWrite&&a.status==='merged'&&!archived&&!sourceArchived&&!parentArchived&&<button disabled={busy} onClick={()=>run(async()=>startDraft(await api(`/artifacts/${a.id}/replacement`,'POST')))}>Draft replacement</button>}
          <button disabled={busy} onClick={()=>run(()=>open(a.branch_id))}>Source branch{sourceArchived?' (archived)':''}</button>
          {(canWrite||canReview)&&a.status==='draft'&&!archived&&!sourceArchived&&!parentArchived&&<button disabled={busy} onClick={()=>run(()=>startDraft(a))}>Review</button>}
          {canReview&&a.status==='merged'&&!archived&&!parentArchived&&(a.stale?<button disabled={busy} onClick={()=>Rev(a)}>Revalidate & restore</button>:<button disabled={busy} onClick={()=>run(async()=>{await api(`/artifacts/${a.id}/stale`,'POST',{expected_revision:a.revision});await open(id)})}>Mark stale</button>)}
          </article>
        })}
      </>}
    </section>
    {deletion&&<LifecycleDialog plan={deletion} archived={archived} busy={busy} error={err} onClose={()=>Del(null)} onArchive={onArchive} onDelete={onDelete}/>}
    {knowledgeDetails&&<KnowledgeDetails artifact={knowledgeDetails} onClose={()=>K(null)} onMessage={openSource}/>}
    {showTeam&&<TeamDialog workspace={workspace} user={user} onClose={()=>ST(false)} onSelect={async wid=>{await onSelect(wid);ST(false)}}/>}
    {showPassword&&<PasswordDialog onClose={()=>SP(false)} onChanged={onLogout}/>}
    {showEvaluation&&<EvaluationDialog onClose={()=>EV(false)}/>}
    {showUsage&&<UsageDialog chatId={id} onClose={()=>U(false)}/>}
    {showJobs&&<JobsDialog userId={user.id} role={workspace.role} onClose={()=>JB(false)} onOpen={cid=>{JB(false);run(()=>open(cid))}}/>}
    {revalidation&&<RevalidateDialog artifact={revalidation} busy={busy} error={err} onClose={()=>Rev(null)} onSave={onRevalidate}/>}

  </div>
}
function WorkspaceShell({user,onLogout}){
  const personal={id:user.workspace_id,name:'Personal workspace',kind:'personal',role:'owner',owner_id:user.id};
  const [workspaces,W]=useState([personal]),[selected,S]=useState(user.workspace_id);
  const active=workspaces.find(w=>w.id===selected)||workspaces.find(w=>w.id===user.workspace_id)||personal;
  // All requests take a snapshot of the selected ID when fetch begins. The keyed child clears prior chat state on switch or role change.
  setActiveWorkspace(active.id);
  const load=async()=>{const rows=await api('/workspaces');W(rows);return rows};
  useEffect(()=>{
    let stopped=false,t;
    const poll=async()=>{try{const rows=await api('/workspaces');if(!stopped){W(rows);S(prev=>rows.some(w=>w.id===prev)?prev:user.workspace_id)}}catch{}finally{if(!stopped)t=setTimeout(poll,6000)}};
    poll();return()=>{stopped=true;clearTimeout(t)}
  },[user.id]);
  const select=async wid=>{
    const rows=workspaces.some(w=>w.id===wid)?workspaces:await load();
    if(!rows.some(w=>w.id===wid))throw Error('Workspace unavailable.');
    S(wid);
  };
  return <App key={user.id+':'+active.id+':'+active.role} user={user} workspace={active} workspaces={workspaces} onSelect={select} onLogout={async()=>{await onLogout();setActiveWorkspace(null)}}/>
}
createRoot(document.getElementById('root')).render(<AuthGate>{(user,onLogout)=><WorkspaceShell key={user.id} user={user} onLogout={onLogout}/>}</AuthGate>);
