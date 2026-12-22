import {describe,it,expect} from 'vitest';
import {diffWordsWithSpace} from 'diff';
import fixture from '../../releases/MW-2027.2/corpus/matters/D-02/matter.json';
import {positionLabel,citationLocation} from '../src/types';
describe('Display-only redline integrity',()=>{
 for(const unit of fixture.tracker){it(`reconstructs both exact wordings for ${unit.redline_id}`,()=>{
   const parts=diffWordsWithSpace(unit.original_text,unit.proposed_text);
   expect(parts.filter(p=>!p.added).map(p=>p.value).join('')).toBe(unit.original_text);
   expect(parts.filter(p=>!p.removed).map(p=>p.value).join('')).toBe(unit.proposed_text);
   expect(parts.some(p=>p.added||p.removed)).toBe(true);
 });}
 it('does not convert unknown states into a negotiating recommendation',()=>expect(positionLabel(null)).toBe('Not assessed'));
 it('distinguishes XML locations, PDF pages and screenshots',()=>{
  expect(citationLocation({page:null,paragraph:8})).toBe('XML paragraph 8');
  expect(citationLocation({page:2,paragraph:null})).toBe('Page 2');
  expect(citationLocation({page:null,paragraph:null})).toBe('PNG screenshot');
 });
});
