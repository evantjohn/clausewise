import {diffWordsWithSpace} from 'diff';
export function Redline({original,proposed}:{original:string;proposed:string}){
 return <p className="clause-text redline-text" aria-label="Proposed wording with additions and deletions">{diffWordsWithSpace(original,proposed).map((part,i)=>part.added?<ins key={i} aria-label={'Added: '+part.value}>{part.value}</ins>:part.removed?<del key={i} aria-label={'Removed: '+part.value}>{part.value}</del>:<span key={i}>{part.value}</span>)}</p>;
}
