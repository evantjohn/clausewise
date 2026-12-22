import type {Action,Catalogue,MatterView,Source} from './types';

let sessionId:string|null=null;
let starting:Promise<Catalogue>|null=null;
export class WorkspaceError extends Error {constructor(message:string,public status:number){super(message);}}
async function request<T>(path:string,init:RequestInit={}):Promise<T>{
 const response=await fetch('/api/workspace'+path,{...init,headers:{'Content-Type':'application/json',...(sessionId?{'X-Workspace-Session':sessionId}:{}),...init.headers}});
 if(!response.ok){const body=await response.json().catch(()=>({detail:'The local application could not complete this request.'}));throw new WorkspaceError(typeof body.detail==='string'?body.detail:'The command was rejected. Check the selected matter and try again.',response.status);}
 return response.json() as Promise<T>;
}
export function startWorkspace():Promise<Catalogue>{
 if(!starting)starting=request<Catalogue>('/sessions',{method:'POST'}).then(data=>{sessionId=data.session_id!;return data;}).catch(e=>{starting=null;throw e;});
 return starting;
}
export const getMatter=(id:string)=>request<MatterView>('/matters/'+encodeURIComponent(id));
const version=(v:MatterView)=>({matter_id:v.matter.matter_id,expected_run_id:v.run_id,revision:v.revision});
export const loadAssessment=(v:MatterView,mode:'curated'|'live',profile:string|null)=>request<MatterView>('/analyses',{method:'POST',body:JSON.stringify({...version(v),mode,profile,confirmed:true})});
export const saveDecision=(v:MatterView,unit_id:string,action:Action,reason:string)=>request<MatterView>('/decisions',{method:'POST',body:JSON.stringify({...version(v),unit_id,action,reason})});
export const loadSource=(id:string,page:number|null,paragraph:number|null,matterId:string)=>{
 const params=new URLSearchParams();if(page!==null)params.set('page',String(page));if(paragraph!==null)params.set('paragraph',String(paragraph));
 return request<Source>('/matters/'+encodeURIComponent(matterId)+'/sources/'+encodeURIComponent(id)+'?'+params);
};
export async function exportReview(matterId:string){
 const response=await fetch('/api/workspace/matters/'+encodeURIComponent(matterId)+'/export',{headers:{'X-Workspace-Session':sessionId!}});
 if(!response.ok)throw new WorkspaceError('The record could not be exported. The current assessment remains unchanged.',response.status);
 const url=URL.createObjectURL(await response.blob());const a=document.createElement('a');a.href=url;a.download=matterId+'-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
