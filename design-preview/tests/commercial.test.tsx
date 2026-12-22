/// <reference types="vite/client" />
import {afterEach,describe,it,expect,vi} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import {Workbench} from '../src/Workbench';
import {MatterRegister} from '../src/MatterRegister';
import {ReviewDetails} from '../src/ReviewDetails';
import type {Snapshot,MatterView} from '../src/types';
import policy from '../../releases/MW-2027.2/corpus/policy/policy.json';

const reviews=import.meta.glob('../../demo/curated/D-*.json',{eager:true,import:'default'}) as Record<string,Snapshot['review']>;
const no=()=>{};
afterEach(()=>{vi.unstubAllGlobals();vi.resetModules();});

describe('Generic commercial presentation across every curated route',()=>{
 for(const [path,review] of Object.entries(reviews))it(path.split('/').at(-1)!,()=>{
  const snapshot={matter:{matter_id:review.matter_id,customer:'Source customer Ltd'},units:review.units.map(a=>({unit_id:a.unit_id,tracker_id:a.unit_id.startsWith('DOCX:')?null:a.unit_id,clause_ref:'11.1',original:'Authoritative original fixture',proposed:'Customer-proposed fixture',document_id:'SOURCE',paragraph:3})),review,policy,state:{provisional_status:'negotiate',evidence_completeness:'complete',human_review_progress:'not_started',pending_approvals:[],warnings:[]},actions:Object.fromEntries(review.units.map(a=>[a.unit_id,a.action])),events:[],reviewed_ids:[],sales_stale:false,origin:'curated_demo',source_current:true} as unknown as Snapshot;
  for(const a of review.units){
   const html=renderToStaticMarkup(<Workbench snapshot={snapshot} selected={a.unit_id} onSelect={no} drafts={{}} onDraft={no} onSave={no} saving={false} error="" onSummary={no} onExport={no}/>);
   expect(html).toContain('Customer request');expect(html).toContain('Customer-proposed fixture');
   expect(html).toContain('ORIGINAL ASSESSMENT RECOMMENDATION');expect(html).toContain('action-'+a.action);
   expect(html).toContain('Your counsel decision');expect(html).toContain('Reason for this decision');
   expect(html).toContain('Conditions &amp; specialist authority');
   if(a.counter_language){expect(html).toContain('Proposed replacement wording');expect(html).toContain('<blockquote>');}
   if(a.unit_id.startsWith('DOCX:'))expect(html).toContain('Additional authoritative amendment absent from the tracker');
   expect(html).not.toContain('Curated action examples'); // No matter-specific demo selector in the application.
  }
 });
 it('keeps original/counsel distinctions, saved rationale and stale Sales messaging',()=>{
  const review=Object.values(reviews).find(x=>x.matter_id==='D-02')!;
  const snapshot={matter:{matter_id:'D-02',customer:'Customer'},units:[{unit_id:review.units[0].unit_id,tracker_id:'R1',clause_ref:'11.1',original:'Original',proposed:'Proposal',document_id:'SOURCE',paragraph:3}],review,policy,state:{provisional_status:'escalate',evidence_completeness:'blocked',human_review_progress:'in_progress',pending_approvals:['FINANCE'],warnings:[]},actions:{[review.units[0].unit_id]:'reject'},events:[{unit_id:review.units[0].unit_id,action:'reject',reason:'Recorded source-based rationale'}],reviewed_ids:[review.units[0].unit_id],sales_stale:true} as unknown as Snapshot;
  const html=renderToStaticMarkup(<Workbench snapshot={snapshot} selected={snapshot.units[0].unit_id} onSelect={no} drafts={{}} onDraft={no} onSave={no} saving={false} error="" onSummary={no} onExport={no}/>);
  expect(html).toContain('Original');expect(html).toContain('Counsel');expect(html).toContain('Recorded counsel override');
  expect(html).toContain('Recorded source-based rationale');expect(html).toContain('Sales draft outdated');expect(html).toContain('Finance · Pending');
 });
 it('has an honest empty register and available source/review actions for every row',()=>{
  const rows=Array.from({length:8},(_,i)=>({id:`D-0${i+1}`,customer:`Synthetic ${i+1}`,units:3,supplementary:0,documents:4,state:null,origin:null}));
  const html=renderToStaticMarkup(<MatterRegister operational matters={rows} onOpen={no} currentId={null}/>);
  expect((html.match(/Open review for Synthetic/g)||[]).length).toBe(8);
  expect(html).toContain('Not assessed');expect(html).not.toContain('Continue Ternhaven');
 });
 it('does not pretend an empty record contains human or model decisions',()=>{
  const html=renderToStaticMarkup(<ReviewDetails view={{review:null} as MatterView} section="records" onExport={no}/>);
  expect(html).toContain('No assessment loaded');expect(html).not.toContain('counsel_events');
 });
});

describe('Commercial transport commands',()=>{
 it('never requests assessment on bootstrap, selection or source inspection, and sends versioned explicit commands',async()=>{
  const fetch=vi.fn().mockResolvedValue({ok:true,json:async()=>({session_id:'local-session'})});vi.stubGlobal('fetch',fetch);
  const api=await import('../src/workspaceApi');
  await api.startWorkspace();await api.startWorkspace();await api.getMatter('D-08');await api.loadSource('source',3,null,'D-07');
  expect(fetch).toHaveBeenCalledTimes(3);expect(fetch.mock.calls.every(([path])=>!path.includes('/analyses'))).toBe(true);
  const view={matter:{matter_id:'D-08'},run_id:'immutable-run',revision:4} as MatterView;
  await api.saveDecision(view,'DOCX:source:p8:16.3','counter','Keep the protected category');
  expect(JSON.parse(fetch.mock.calls[3][1].body)).toEqual({matter_id:'D-08',expected_run_id:'immutable-run',revision:4,unit_id:'DOCX:source:p8:16.3',action:'counter',reason:'Keep the protected category'});
  await api.loadAssessment(view,'curated','standard_protected');
  expect(JSON.parse(fetch.mock.calls[4][1].body)).toEqual({matter_id:'D-08',expected_run_id:'immutable-run',revision:4,mode:'curated',profile:'standard_protected',confirmed:true});
 });
 it('surfaces bounded failures without retrying or discarding the callers record',async()=>{
  const fetch=vi.fn().mockResolvedValue({ok:false,status:409,json:async()=>({detail:'This review changed.'})});vi.stubGlobal('fetch',fetch);
  const api=await import('../src/workspaceApi');await expect(api.getMatter('D-01')).rejects.toThrow('This review changed.');
  expect(fetch).toHaveBeenCalledTimes(1);
 });
});
