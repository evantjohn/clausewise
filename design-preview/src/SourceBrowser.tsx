import {useEffect,useState} from 'react';
import type {MatterView,Source} from './types';
import {loadSource} from './workspaceApi';

export function SourceBrowser({view}:{view:MatterView}){
 const [id,setId]=useState(view.source_inventory[0]?.id??'');
 const doc=view.source_inventory.find(d=>d.id===id);
 const [location,setLocation]=useState(0);
 const [cachedSource,setSource]=useState<Source|null>(null);const [error,setError]=useState('');
 const page=doc?.kind==='pdf'?doc.pages[location]?.number??null:null;
 const paragraph=doc?.kind==='docx'?doc.paragraphs[location]??null:null;
 const source=cachedSource?.id===id&&cachedSource.page===page&&cachedSource.paragraph===paragraph?cachedSource:null;
 useEffect(()=>{let active=true;setSource(null);setError('');if(doc)loadSource(id,page,paragraph,view.matter.matter_id).then(s=>{if(active)setSource(s);}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;};},[id,page,paragraph,view.matter.matter_id,doc]);
 return <div className="source-browser"><p className="quiet-note">Prepared original sources · Extraction and rendering are not legal verification. Image observations require comparison with the original.</p>
 <label className="field-label" htmlFor="document-choice">Source document</label><select id="document-choice" className="full-select" value={id} onChange={e=>{setId(e.target.value);setLocation(0);}}>{view.source_inventory.map(d=><option key={d.id} value={d.id}>{d.id} · {d.filename}</option>)}</select>
 {doc&&<><p className="source-filename">{doc.authority.replaceAll('_',' ')} · {doc.kind.toUpperCase()}</p>{doc.kind!=='png'&&<><label className="field-label" htmlFor="document-location">{doc.kind==='pdf'?'PDF page':'XML paragraph'}</label><select className="full-select" id="document-location" value={location} onChange={e=>setLocation(Number(e.target.value))}>{(doc.kind==='pdf'?doc.pages.map(x=>x.number):doc.paragraphs).map((n,i)=><option key={n} value={i}>{doc.kind==='pdf'?'Page':'XML paragraph'} {n}{doc.kind==='pdf'&&doc.pages[i].image?' · Image interpretation required':''}</option>)}</select></>}</>}
 {error&&<p role="alert" className="error-text">{error}</p>}{!source&&!error&&<p role="status">Loading original source…</p>}{source&&<><h3>Original source · {source.id}{source.page?` · Page ${source.page}`:source.paragraph?` · XML paragraph ${source.paragraph}`:''}</h3>{source.warnings.map((w,i)=><p key={i} className="source-warning">{w}</p>)}{source.image&&<img className="source-image" src={source.image} alt={`${source.filename}${source.page?`, page ${source.page}`:''}. Original image; interpretation is not text-verified.`}/>} {source.original_text!==undefined&&source.original_text!==source.text&&<><h3>Authoritative original</h3><pre className="source-text">{source.original_text}</pre><h3>Authoritative proposed</h3></>}<pre className="source-text">{source.text||'No extractable text. Inspect the original image; no OCR text is fabricated.'}</pre></>}
 </div>;
}
