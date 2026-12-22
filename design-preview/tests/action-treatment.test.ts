import {describe,it,expect} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import {ActionLabel,actionIcon} from '../src/ActionLabel';
import {nextStep} from '../src/reviewCopy';
import accept from '../../demo/curated/D-03--preferred.json';
import counter from '../../demo/curated/D-02--preferred.json';
import reject from '../../demo/curated/D-05--preferred.json';
import {createElement} from 'react';

describe('Semantic recommendation presentation',()=>{
 for(const action of ['accept','counter','escalate','reject'] as const){
  it(`${action} has an icon, explicit label and separate original/counsel context`,()=>{
   const original=renderToStaticMarkup(createElement(ActionLabel,{action,prefix:'Original'}));
   const counsel=renderToStaticMarkup(createElement(ActionLabel,{action,prefix:'Counsel'}));
   expect(original).toContain('action-'+action);expect(original).toContain('<svg');expect(original).toContain('Original');
   expect(counsel).toContain('Counsel');expect(nextStep[action]).toBeTruthy();
  });
 }
 it('uses distinct icons so colour is never the sole differentiator',()=>expect(new Set(Object.values(actionIcon)).size).toBe(4));
 it('covers all four genuine curated actions and supplementary assessment',()=>{
  const units=[...accept.units,...counter.units,...reject.units];
  expect(new Set(units.map(u=>u.action))).toEqual(new Set(['accept','counter','escalate','reject']));
  expect(counter.units.some(u=>u.unit_id.startsWith('DOCX:'))).toBe(true);
 });
 it('maintains at least 4.5:1 text contrast on each action tint',()=>{
  const luminance=(hex:string)=>{const rgb=hex.match(/\w\w/g)!.map(c=>parseInt(c,16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;};
  for(const [ink,tint] of [['256346','edf7f0'],['294f9f','edf2fd'],['885500','fff5df'],['a13f35','fff0ed']]){
   expect((luminance(tint)+.05)/(luminance(ink)+.05)).toBeGreaterThanOrEqual(4.5);
  }
 });
});
