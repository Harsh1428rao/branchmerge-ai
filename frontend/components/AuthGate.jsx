import React,{useState,useEffect} from 'react';
import {api} from '../api.js';

export default function AuthGate({children}){
  const [user,U]=useState(null),[checking,C]=useState(true),[offline,O]=useState('');
  const [mode,M]=useState('login'),[email,E]=useState(''),[password,P]=useState(''),[error,R]=useState(''),[busy,B]=useState(false);
  const check=async()=>{
    C(true);O('');
    try{U(await api('/auth/me'))}
    catch(e){U(null);if(e.status!==401)O(e.message)}
    finally{C(false)}
  };
  useEffect(()=>{
    check();
    const expired=()=>{U(null);P('');R('Your session has expired. Sign in again.');M('login')};
    window.addEventListener('branchmerge-session-expired',expired);
    return ()=>window.removeEventListener('branchmerge-session-expired',expired)
  },[]);
  const submit=async e=>{
    e.preventDefault();if(busy)return;
    B(true);R('');
    try{const next=await api('/auth/'+mode,'POST',{email,password});P('');U(next);O('')}
    catch(e){R(e.message)}
    finally{B(false)}
  };
  const logout=async()=>{
    try{await api('/auth/logout','POST')}
    catch(e){if(e.status!==401)throw e}
    U(null);P('');R('');M('login')
  };
  if(user)return children(user,logout);
  return <div className="auth-page"><section className="auth-card">
    <div className="auth-brand">⑂ BranchMerge</div>
    {checking?<><h1>Loading your workspace</h1><p>Checking your session…</p></>:offline?<><h1>Backend unavailable</h1><p role="alert" className="error">{offline}</p><button onClick={check}>Retry</button></>:<>
      <h1>{mode==='login'?'Sign in to your workspace':'Create your private workspace'}</h1>
      <form className="auth-form" onSubmit={submit}>
        <label>Email<input type="email" autoComplete="email" required maxLength={254} value={email} onChange={e=>E(e.target.value)} disabled={busy}/></label>
        <label>Password<input type="password" autoComplete={mode==='login'?'current-password':'new-password'} required minLength={mode==='register'?12:1} maxLength={128} value={password} onChange={e=>P(e.target.value)} disabled={busy}/></label>
        {mode==='register'&&<small>Use at least 12 characters. This local app does not send verification emails.</small>}
        {error&&<p className="error" role="alert">{error}</p>}
        <button disabled={busy}>{busy?'Please wait…':mode==='login'?'Sign in':'Create account'}</button>
      </form>
      <div className="auth-switch">{mode==='login'?'New to BranchMerge?':'Already registered?'} <button className="link" disabled={busy} onClick={()=>{M(mode==='login'?'register':'login');R('');P('')}}>{mode==='login'?'Create an account':'Sign in'}</button></div>
    </>}
  </section></div>
}
