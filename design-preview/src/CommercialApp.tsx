import {useEffect,useRef,useState} from 'react';
import type {Catalogue,Draft,MatterView,Snapshot} from './types';
import {profileLabel} from './types';
import {startWorkspace,getMatter,loadAssessment,saveDecision,loadSource,exportReview} from './workspaceApi';
import {MatterRegister} from './MatterRegister';
import {Workbench} from './Workbench';
import {Modal} from './Modal';
import {SourceBrowser} from './SourceBrowser';
import {ReviewDetails} from './ReviewDetails';
import {Icon} from './Icon';

function AssessmentDialog({view,busy,onLoad,onClose}:{view:MatterView;busy:boolean;onLoad:(mode:'curated'|'live',profile:string|null)=>void;onClose:()=>void}){
 const [profile,setProfile]=useState(view.profile??view.profiles[0]??'');const [confirmed,setConfirmed]=useState(false);
 return <><p className="modal-intro">{view.matter.customer} · Choose a complete authored negotiating package. Action-only overrides do not establish an alternative route.</p>
 {view.review&&<div className="summary-notice">Replacing this assessment resets its counsel events and drafts. Other matters are preserved. Export the current record before proceeding.</div>}
 <label className="field-label" htmlFor="route-profile">Curated negotiating package</label><select className="full-select" id="route-profile" value={profile} disabled={busy} onChange={e=>{setProfile(e.target.value);setConfirmed(false);}}>{view.profiles.map(p=><option key={p} value={p}>{profileLabel(p)}</option>)}</select>
 <p className="quiet-note">Authored responses pass through the Python schemas and consistency checks. They are not observed model performance. This public demonstration cannot initiate model requests.</p>
 <label className="confirmation-check"><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/><span>{view.review?'I confirm replacement of the current assessment and its counsel decisions.':'Load this labelled, authored demonstration.'}</span></label>
 <div className="dialog-actions"><button className="secondary-button" disabled={busy} onClick={onClose}>Cancel</button><button className="primary-button" disabled={busy||!confirmed||!profile} onClick={()=>onLoad('curated',profile)}>{busy?'Validating assessment…':view.review?'Replace assessment':'Load curated assessment'}</button></div></>;
}

export function CommercialApp(){
 const [catalogue,setCatalogue]=useState<Catalogue|null>(null);const [view,setView]=useState<MatterView|null>(null);
 const [screen,setScreen]=useState<'register'|'review'>('register');const [loading,setLoading]=useState(false);const [busy,setBusy]=useState(false);const [error,setError]=useState('');
 const [selected,setSelected]=useState<Record<string,string>>({});const [drafts,setDrafts]=useState<Record<string,Record<string,Draft>>>({});
 const [modal,setModal]=useState<'summary'|'records'|'policy'|'sources'|'assessment'|'about'|null>(null);
 const sequence=useRef(0);const mounted=useRef(true);
 const apply=(data:MatterView)=>{setView(data);setCatalogue(c=>({...c!,matters:data.matters}));};
 const begin=()=>{setError('');startWorkspace().then(c=>{if(mounted.current)setCatalogue(c);}).catch(e=>{if(mounted.current)setError(e.message);});};
 useEffect(()=>{mounted.current=true;begin();return()=>{mounted.current=false;};},[]);
 const open=async(id:string)=>{
  if(busy)return;const n=++sequence.current;setScreen('review');setModal(null);setLoading(true);setError('');
  try{const data=await getMatter(id);if(n===sequence.current&&mounted.current)apply(data);}
  catch(e){if(n===sequence.current&&mounted.current){setView(previous=>previous?.matter.matter_id===id?{...previous,source_current:false}:null);setError((e as Error).message);}}
  finally{if(n===sequence.current&&mounted.current)setLoading(false);}
 };
 useEffect(()=>{if(screen!=='review'||loading)return;const frame=requestAnimationFrame(()=>document.getElementById(view?.review?'matter-title':'unassessed-title')?.focus());return()=>cancelAnimationFrame(frame);},[screen,loading,view?.matter.matter_id,view?.run_id]);
 const showDetails=async(section:'policy'|'records')=>{if(busy||loading)return;if(view){setModal(section);return;}setLoading(true);setError('');try{const data=await getMatter(catalogue?.matters[0].id??'');apply(data);setModal(section);}catch(e){setError((e as Error).message);}finally{setLoading(false);}};
 const register=()=>{if(busy)return;sequence.current++;setLoading(false);setScreen('register');setModal(null);setError('');};
 const record=async(unit:string,draft:Draft)=>{
  if(!view||busy)return;setBusy(true);setError('');
  try{const updated=await saveDecision(view,unit,draft.action,draft.reason);if(mounted.current)apply(updated);}
  catch(e){if(mounted.current)setError((e as Error).message);}
  finally{if(mounted.current)setBusy(false);}
 };
 const analyse=async(mode:'curated'|'live',profile:string|null)=>{
  if(!view||busy)return;setBusy(true);setError('');
  try{const data=await loadAssessment(view,mode,profile);if(mounted.current){setDrafts(ds=>{const kept={...ds};if(view.run_id)delete kept[view.run_id];return kept;});apply(data);setSelected(s=>({...s,[data.matter.matter_id]:data.units[0].unit_id}));setModal(null);}}
  catch(e){if(mounted.current)setError((e as Error).message);}
  finally{if(mounted.current)setBusy(false);}
 };
 const exportCurrent=()=>{if(view?.review)exportReview(view.matter.matter_id).catch(e=>setError(e.message));};
 const key=view?.run_id??'unassessed';
 return <div className="application-shell"><a className="skip-link" href="#main-content">Skip to main content</a><aside className="sidebar" aria-label="Application navigation"><div className="brand"><span>Contract Review</span></div><div className="workspace-label">COMMERCIAL LEGAL</div><nav className="primary-navigation"><button className={screen==='register'&&!modal?'active':''} disabled={busy} onClick={register}><Icon name="grid"/>Matter register</button><button disabled={busy||!catalogue||loading} className={modal==='policy'?'active':''} onClick={()=>showDetails('policy')}><Icon name="book"/>Negotiation playbook</button><button disabled={busy||!catalogue||loading} className={modal==='records'?'active':''} onClick={()=>showDetails('records')}><Icon name="record"/>Review record</button></nav>{view&&<><div className="sidebar-section-label">CURRENT MATTER</div><button disabled={busy} className={'current-review '+(screen==='review'?'active':'')} onClick={()=>open(view.matter.matter_id)}><span className="small-file"><Icon name="file" size={16}/></span><span>{view.matter.customer.replace(/ Ltd$/,'')}<small>{view.matter.matter_id} · {view.review?view.origin==='curated_demo'?'Curated assessment':'Live assessment':'Not assessed'}</small></span></button></>}<div className="sidebar-footer"><div className="organisation-mark">MW</div><div><strong>Morrowgate Workflow</strong><small>Independent synthetic environment</small></div></div></aside>
 <div className="main-shell"><header className="application-header"><nav className="breadcrumbs" aria-label="Breadcrumb"><span>Commercial Legal</span><Icon name="chevron" size={13}/><button disabled={busy} onClick={register}>Matters</button>{screen==='review'&&view&&!loading&&<><Icon name="chevron" size={13}/><span aria-current="page">{view.matter.customer.replace(/ Ltd$/,'')}</span></>}</nav><button className="provenance-indicator" disabled={busy} onClick={()=>setModal('about')}><span className="provenance-dot"/>Synthetic data<span className="header-divider"/>{screen==='review'&&view?.review?view.origin==='curated_demo'?'Authored curated assessment':'Live provisional assessment':'Local commercial workspace'}<Icon name="info" size={14}/></button></header>
 <div id="main-content" tabIndex={-1} className={'main-content '+(screen==='review'&&view?.review&&!loading?'review-screen':'')}>
 {!catalogue?<div className="loading-state" role="status"><Icon name="file" size={24}/><h1>{error?'Workspace unavailable':'Preparing the local workspace'}</h1><p>{error||'Preparing the eight approved synthetic matters. No model request is made.'}</p>{error&&<button className="secondary-button" onClick={begin}>Retry local connection</button>}</div>:<>
 {error&&<div className="global-error" role="alert"><p>{error} Your existing record and draft are retained if the command failed.</p>{view&&!busy&&<button className="text-button" onClick={()=>open(view.matter.matter_id)}>Reload current matter</button>}</div>}
 {loading?<div className="loading-state" role="status"><Icon name="file" size={24}/><h1>Opening matter</h1><p>Checking local sources. No analysis is requested.</p></div>:screen==='register'?<MatterRegister operational matters={catalogue.matters} currentId={view?.matter.matter_id??null} onOpen={open}/>:view?.review&&view.state?<Workbench key={key} snapshot={view as unknown as Snapshot} selected={selected[view.matter.matter_id]??view.units[0].unit_id} onSelect={id=>setSelected(s=>({...s,[view.matter.matter_id]:id}))} drafts={drafts[key]??{}} onDraft={(id,d)=>setDrafts(ds=>({...ds,[key]:{...ds[key],[id]:d}}))} onSave={record} saving={busy} error="" onSummary={()=>setModal('summary')} onExport={exportCurrent} onSources={()=>setModal('sources')} onAssessment={()=>setModal('assessment')} sourceLoader={loadSource}/>:view?<section className="matter-preparation" aria-labelledby="unassessed-title"><div className="page-heading"><div><p className="eyebrow">{view.matter.matter_id} · NOT ASSESSED</p><h1 id="unassessed-title" tabIndex={-1}>{view.matter.customer.replace(/ Ltd$/,'')}</h1><p>{view.units.length} authoritative amendments · {view.units.filter(u=>!u.tracker_id).length} supplementary · {view.source_inventory.length} sources</p></div><button className="primary-button" onClick={()=>setModal('assessment')}>Load assessment<Icon name="arrow" size={16}/></button></div><p className="matter-cover-note">{view.matter.cover_note}</p><div className="preparation-actions"><button className="secondary-button" onClick={()=>setModal('sources')}><Icon name="file" size={16}/>Inspect source documents</button><button className="secondary-button" onClick={()=>setModal('policy')}><Icon name="book" size={16}/>Negotiation playbook</button></div><h2>Prepared amendments</h2><p className="quiet-note">Authoritative wording only. Preparation does not establish evidence completeness, negotiating status or human review.</p>{view.discrepancies.map((d,i)=><p className="source-warning" key={i}>{d}</p>)}{view.preparation_warnings.length>0&&<details><summary>Source preparation qualifications ({view.preparation_warnings.length})</summary>{view.preparation_warnings.map((w,i)=><p className="quiet-note" key={i}>{w}</p>)}</details>}{view.units.map(u=><details className="input-unit" key={u.unit_id}><summary>Clause {u.clause_ref}{!u.tracker_id?' · Additional authoritative amendment · Not in tracker':''}</summary><small>{u.unit_id} · {u.document_id} · XML paragraph {u.paragraph}</small><h3>Original</h3><p>{u.original}</p><h3>Customer proposal</h3><p>{u.proposed}</p></details>)}</section>:<div className="empty-state"><h2>No matter open</h2><button className="secondary-button" onClick={register}>Return to matter register</button></div>}
 </>}
 </div></div>
 {modal&&<Modal title={{summary:'Matter summary',records:'Review record',policy:'Negotiation playbook',sources:'Source documents',assessment:view?.review?'Replace assessment':'Load assessment',about:'About this workspace'}[modal]} onClose={()=>{if(!busy)setModal(null);}} wide={['summary','policy','sources'].includes(modal)}>
 {error&&<p role="alert" className="error-text">{error}</p>}
 {modal==='about'?<><p className="modal-intro">Independent portfolio application · Curated-only public demonstration · Independently authored Morrowgate Workflow synthetic environment.</p><p>Curated demonstrations are authored examples, not observed model performance. They use the same Python schemas, source checks and decision workflow as live responses.</p><p>Negotiating position, evidence completeness and human review are separate. Accept is not specialist approval or execution clearance.</p><p>Records are temporary, isolated to this browser session and expire after inactivity or a server restart. Export before closing. A refresh starts a new browser session; no persistent identity or approval system is implied.</p><p>This public application accepts curated demonstrations only. No model request can be initiated through its API or interface. No external messages are sent.</p></>:view&&(modal==='assessment'?<AssessmentDialog key={key} view={view} busy={busy} onLoad={analyse} onClose={()=>setModal(null)}/>:modal==='sources'?<SourceBrowser key={view.matter.matter_id} view={view}/>:<ReviewDetails view={view} section={modal} onExport={exportCurrent}/>)}
 {busy&&<p className="busy-status" role="status">Processing the explicitly requested command. Keep this page open; no second request will be started.</p>}
 </Modal>}
 </div>;
}
