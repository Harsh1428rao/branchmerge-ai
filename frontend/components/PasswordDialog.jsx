import React,{useState,useRef,useEffect} from 'react';
import {api} from '../api.js';

export default function PasswordDialog({onClose,onChanged}){
  const dialog=useRef(null),[current,C]=useState(''),[next,N]=useState(''),[confirm,F]=useState(''),[busy,B]=useState(false),[error,E]=useState('');
  useEffect(()=>{dialog.current?.showModal()},[]);
  async function submit(e){
    e.preventDefault();
    if(busy)return;
    if(next!==confirm){E('New passwords do not match.');return}
    B(true);E('');
    try{
      await api('/auth/password','POST',{current_password:current,new_password:next});
      C('');N('');F('');
      await onChanged();
    }catch(e){E(e.message)}
    finally{B(false)}
  }
  return <dialog ref={dialog} className="lifecycle-dialog" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <div className="dialog-heading"><h2>Change password</h2><button className="quiet" disabled={busy} onClick={onClose} aria-label="Close">×</button></div>
    <p>All your sessions will be signed out after the password changes.</p>
    <form className="auth-form" onSubmit={submit}>
      <label>Current password<input type="password" autoComplete="current-password" required maxLength={128} value={current} onChange={e=>C(e.target.value)} disabled={busy}/></label>
      <label>New password<input type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={next} onChange={e=>N(e.target.value)} disabled={busy}/></label>
      <label>Confirm new password<input type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={confirm} onChange={e=>F(e.target.value)} disabled={busy}/></label>
      {error&&<p className="error" role="alert">{error}</p>}
      <button disabled={busy}>{busy?'Changing…':'Change password and sign out'}</button>
    </form>
  </dialog>
}
