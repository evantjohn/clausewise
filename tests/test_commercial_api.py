"""Local release-candidate transport checks. No provider or evaluator calls."""
import asyncio
import json
from dataclasses import replace
from unittest.mock import patch

import httpx
import pytest

pytest.importorskip('fastapi')
from clausewise.commercial_api import create_app
from clausewise.demo import profiles
from clausewise.engine import ReviewFailure
from clausewise.pdf_adapter import PreparationError
from clausewise.preparation import prepare_matter


def scenario(callback, *, live_enabled=False):
    async def run():
        app=create_app(live_enabled=live_enabled)
        with patch('clausewise.engine.run_live',side_effect=AssertionError('No real provider requests')):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver') as c:
                start=await c.post('/api/workspace/sessions')
                assert start.status_code==201
                d=start.json();h={'X-Workspace-Session':d['session_id']}
                await callback(c,d,h,app)
    asyncio.run(run())


def analysis(mid,profile='preferred',run_id=None,revision=0,**kw):
    return dict(matter_id=mid,expected_run_id=run_id,revision=revision,mode='curated',profile=profile,confirmed=True,**kw)


def command(d,uid,action='accept',reason='Counsel reviewed the source and selected this response.'):
    return dict(matter_id=d['matter']['matter_id'],expected_run_id=d['run_id'],revision=d['revision'],unit_id=uid,action=action,reason=reason)


def test_register_opens_unassessed_and_all_navigation_is_local():
    async def check(c,d,h,a):
        assert len(d['matters'])==8 and sum(x['units'] for x in d['matters'])==30
        assert sum(x['supplementary'] for x in d['matters'])==2
        assert all(x['state'] is None for x in d['matters'])
        assert sum(len(x['profiles']) for x in d['matters'])==12 and not d['live_enabled']
        for row in d['matters']:
            r=await c.get('/api/workspace/matters/'+row['id'],headers=h)
            assert r.status_code==200
            v=r.json();assert v['review'] is None and v['run_id'] is None
            assert len(v['units'])==row['units'] and v['source_inventory']
            assert 'acceptable_routes' not in json.dumps(v) and '/Users/' not in json.dumps(v)
        assert all(x['state'] is None for x in (await c.get('/api/workspace/register',headers=h)).json()['matters'])
        assert not a.state.sessions[d['session_id']].records
    scenario(check)


CASES=[(f'D-{i:02}',p) for i in range(1,9) for p in profiles(f'D-{i:02}')]


@pytest.mark.parametrize('mid,profile',CASES)
def test_all_twelve_curated_packages_are_validated_recordable_and_exportable(mid,profile):
    async def check(c,d,h,a):
        r=await c.post('/api/workspace/analyses',headers=h,json=analysis(mid,profile))
        assert r.status_code==200,r.text
        v=r.json();assert v['origin']=='curated_demo' and v['profile']==profile and v['source_current']
        assert len(v['review']['units'])==len(v['units'])
        original=(await c.get(f'/api/workspace/matters/{mid}/export',headers=h)).json()['original_response']
        # Every unit, including supplementary amendments, reaches the real counsel command.
        for unit in v['units']:
            for action in ['accept','counter','escalate','reject']:
                r=await c.post('/api/workspace/decisions',headers=h,json=command(v,unit['unit_id'],action))
                assert r.status_code==200,r.text
                v=r.json();assert v['actions'][unit['unit_id']]==action
                assert v['review']==original  # original model/curated assessment is immutable
        assert v['state']['human_review_progress']=='reviewed'
        assert v['sales_stale'] is True
        exported=await c.get(f'/api/workspace/matters/{mid}/export',headers=h)
        assert exported.status_code==200 and mid in exported.headers['content-disposition']
        record=exported.json();assert record['original_response']==original
        assert record['original_sales_draft_outdated'] is True
        assert len(record['counsel_events'])==4*len(v['units'])
        assert record['state']==v['state']
        # Actual register status follows saved Python state; other matters are not invented.
        register=(await c.get('/api/workspace/register',headers=h)).json()
        assert sum(x['state'] is not None for x in register['matters'])==1
        assert next(x for x in register['matters'] if x['id']==mid)['state']==v['state']
    scenario(check)


def test_navigation_preserves_each_matter_record_and_alternative_replacement_is_atomic():
    async def check(c,d,h,a):
        v=(await c.post('/api/workspace/analyses',headers=h,json=analysis('D-02'))).json()
        v=(await c.post('/api/workspace/decisions',headers=h,json=command(v,'D02-R1','reject'))).json()
        first=(await c.get('/api/workspace/matters/D-02/export',headers=h)).json()
        await c.post('/api/workspace/analyses',headers=h,json=analysis('D-03'))
        for mid in ['D-03','D-04','D-01','D-02']:
            assert (await c.get('/api/workspace/matters/'+mid,headers=h)).status_code==200
        assert (await c.get('/api/workspace/matters/D-02/export',headers=h)).json()==first
        old=analysis('D-02','standard_discount_counter',v['run_id'],v['revision'])
        unconfirmed={**old,'confirmed':False}
        assert (await c.post('/api/workspace/analyses',headers=h,json=unconfirmed)).status_code==422
        v2=(await c.post('/api/workspace/analyses',headers=h,json=old)).json()
        assert v2['run_id']!=v['run_id'] and v2['revision']==0 and not v2['sales_stale']
        assert v2['profile']=='standard_discount_counter' and not v2['state']['pending_approvals']
        assert sum(x['state'] is not None for x in v2['matters'])==2
        # Stale commands cannot hit the replacement even if event counts match.
        assert (await c.post('/api/workspace/decisions',headers=h,json=command({**v,'revision':0},'D02-R1'))).status_code==409
        assert (await c.post('/api/workspace/analyses',headers=h,json=old)).status_code==409
    scenario(check)


def test_every_source_page_and_paragraph_is_available_in_scope_without_analysis():
    async def check(c,d,h,a):
        scanned=[];seen=set()
        for row in d['matters']:
            mid=row['id'];v=(await c.get('/api/workspace/matters/'+mid,headers=h)).json()
            p=prepare_matter(mid)
            for doc in v['source_inventory']:
                seen.add(doc['id']);prepared=next(x for x in p.documents if x.document_id==doc['id'])
                locations=[{'paragraph':n} for n in doc['paragraphs']] if doc['kind']=='docx' else [{'page':x['number']} for x in doc['pages']] if doc['kind']=='pdf' else [{}]
                for loc in locations:
                    r=await c.get(f"/api/workspace/matters/{mid}/sources/{doc['id']}",headers=h,params=loc)
                    assert r.status_code==200,r.text
                    source=r.json();assert source['filename']==doc['filename']
                    if prepared.pdf:
                        page=prepared.pdf.pages[loc['page']-1]
                        assert source['text']==page.text
                        if page.image:
                            scanned.append((mid,doc['id'],loc['page']))
                            assert source['image'].startswith('data:image/png;base64,') and source['warnings']
                    elif prepared.image:
                        assert source['image'] and source['warnings'] and source['text'] is None
                    else:
                        para=next(x for x in prepared.paragraphs if x[0]==loc['paragraph'])
                        assert (source['original_text'],source['text'])==(para[1],para[2])
                    assert '/Users/' not in json.dumps(source)
        assert len(seen)==49
        assert scanned # This independent corpus's actual bounded image evidence, not the old recruitment files.
        assert not a.state.sessions[d['session_id']].records
        assert (await c.get('/api/workspace/matters/D-01/sources/D02-MARKUP?paragraph=3',headers=h)).status_code==404
        assert (await c.get('/api/workspace/matters/D-02/sources/D02-MARKUP?paragraph=999',headers=h)).status_code==422
        assert (await c.get('/api/workspace/matters/D-02/sources/D02-SALES?page=1',headers=h)).status_code==422
    scenario(check)


def test_source_and_validation_failures_retain_original_records():
    async def check(c,d,h,a):
        v=(await c.post('/api/workspace/analyses',headers=h,json=analysis('D-02'))).json()
        original=(await c.get('/api/workspace/matters/D-02/export',headers=h)).json()
        with patch('clausewise.commercial_api.prepare_matter',side_effect=PreparationError('private internal path')):
            for path,body in [('/decisions',command(v,'D02-R1')),('/analyses',analysis('D-02',run_id=v['run_id']))]:
                r=await c.post('/api/workspace'+path,headers=h,json=body)
                assert r.status_code==409 and 'private internal path' not in r.text
        with patch('clausewise.commercial_api.run_demo',side_effect=ReviewFailure('raw response body')):
            r=await c.post('/api/workspace/analyses',headers=h,json=analysis('D-02',run_id=v['run_id']))
            assert r.status_code==409 and 'raw response body' not in r.text
        p=prepare_matter('D-02')
        changed=replace(p,matter_json=p.matter_json+' ')
        with patch('clausewise.commercial_api.prepare_matter',return_value=changed):
            stale=(await c.get('/api/workspace/matters/D-02',headers=h)).json()
            assert not stale['source_current']
            assert stale['units']==v['units']  # retain the assessed wording, never silently substitute current sources
            assert (await c.get('/api/workspace/matters/D-02/sources/D02-MARKUP?paragraph=3',headers=h)).status_code==409
            assert (await c.post('/api/workspace/decisions',headers=h,json=command(v,'D02-R1'))).status_code==409
        assert (await c.get('/api/workspace/matters/D-02/export',headers=h)).json()==original
        assert not a.state.sessions[d['session_id']].busy
    scenario(check)


def test_one_failed_matter_preparation_does_not_hide_the_catalogue():
    original=prepare_matter
    def prepare(mid):
        if mid=='D-07':raise PreparationError('private source details')
        return original(mid)
    async def check(c,d,h,a):
        failed=next(x for x in d['matters'] if x['id']=='D-07')
        assert failed['preparation_error'] and failed['state'] is None and len(d['matters'])==8
        assert 'private source details' not in json.dumps(d)
        assert (await c.get('/api/workspace/matters/D-07',headers=h)).status_code==409
        assert (await c.get('/api/workspace/matters/D-01',headers=h)).status_code==200
    with patch('clausewise.commercial_api.prepare_matter',side_effect=prepare):scenario(check)


@pytest.mark.parametrize('field,value',[('action','approve'),('reason','  '),('unit_id','invented'),('revision',True),('expected_run_id',None)])
def test_invalid_decisions_and_stale_commands_are_rejected(field,value):
    async def check(c,d,h,a):
        v=(await c.post('/api/workspace/analyses',headers=h,json=analysis('D-01'))).json()
        r=await c.post('/api/workspace/decisions',headers=h,json={**command(v,v['units'][0]['unit_id']),field:value})
        assert r.status_code in [409,422]
        assert (await c.get('/api/workspace/matters/D-01',headers=h)).json()['revision']==0
    scenario(check)


def test_live_is_disabled_unless_explicitly_enabled_and_confirmed():
    async def check(c,d,h,a):
        payload={**analysis('D-01'),'mode':'live','profile':None}
        assert (await c.post('/api/workspace/analyses',headers=h,json=payload)).status_code==403
        assert (await c.post('/api/workspace/analyses',headers=h,json={**payload,'confirmed':'true'})).status_code==422
    scenario(check)


def test_live_cannot_be_enabled_even_with_inherited_configuration():
    with pytest.raises(ValueError,match='curated-only'):
        create_app(live_enabled=True)
    async def check(c,d,h,a):
        with patch('os.environ',{'OPENAI_API_KEY':'fake-test-only','OPENAI_MODEL':'mock-model'}):
            with patch('clausewise.engine.run_live',side_effect=AssertionError('Provider calls forbidden')) as live:
                for mid in [f'D-{i:02}' for i in range(1,9)]:
                    r=await c.post('/api/workspace/analyses',headers=h,json={**analysis(mid),'mode':'live','profile':None})
                    assert r.status_code==403
                live.assert_not_called()
                assert not a.state.sessions[d['session_id']].records
    scenario(check)


def test_sessions_origins_expiry_and_busy_commands_are_bounded():
    async def check(c,d,h,a):
        assert (await c.post('/api/workspace/analyses',headers={**h,'Origin':'https://untrusted.example'},json=analysis('D-01'))).status_code==403
        assert (await c.get('/api/workspace/matters/D-99',headers=h)).status_code==404
        assert (await c.post('/api/workspace/analyses',headers=h,json=analysis('D-01','../../private'))).status_code==422
        s=a.state.sessions[d['session_id']];s.busy.add('D-01')
        assert (await c.post('/api/workspace/analyses',headers=h,json=analysis('D-01'))).status_code==409
        s.busy.clear()
        other=(await c.post('/api/workspace/sessions')).json();other_h={'X-Workspace-Session':other['session_id']}
        await c.post('/api/workspace/analyses',headers=h,json=analysis('D-01'))
        assert all(x['state'] is None for x in (await c.get('/api/workspace/register',headers=other_h)).json()['matters'])
        s.touched-=3601
        assert (await c.get('/api/workspace/register',headers=h)).status_code==404
        assert (await c.get('/api/workspace/matters/D-02/export',headers=other_h)).status_code==409
        assert (await c.get('/api/workspace/health')).json()['mode']=='local-commercial'
    scenario(check)


def test_mid_analysis_source_change_cannot_replace_a_prior_review():
    async def check(c,d,h,a):
        v=(await c.post('/api/workspace/analyses',headers=h,json=analysis('D-01'))).json()
        original=(await c.get('/api/workspace/matters/D-01/export',headers=h)).json()
        p=prepare_matter('D-01');changed=replace(p,matter_json=p.matter_json+' ')
        with patch('clausewise.commercial_api.prepare_matter',side_effect=[p,changed]):
            r=await c.post('/api/workspace/analyses',headers=h,json=analysis('D-01',run_id=v['run_id']))
            assert r.status_code==409 and 'not accepted' in r.text
        assert (await c.get('/api/workspace/matters/D-01/export',headers=h)).json()==original
    scenario(check)


def test_cli_rejects_enable_live_flag():
    import subprocess,sys,os
    from pathlib import Path
    candidate_root=Path(__file__).resolve().parents[1]
    result=subprocess.run([sys.executable,'-m','clausewise.commercial_api','--enable-live'],cwd=candidate_root,env={'PATH':os.defpath,'PYTHONPATH':'src'},capture_output=True,text=True,timeout=20)
    assert result.returncode==2 and 'unrecognized arguments' in result.stderr



def test_built_application_is_served_locally_without_external_assets():
    from pathlib import Path
    import re
    dist=Path(__file__).resolve().parents[1]/'design-preview/dist'
    if not (dist/'index.html').exists():pytest.skip('Build the frontend to check the static entry point.')
    async def check(c,d,h,a):
        r=await c.get('/')
        assert r.status_code==200 and 'Commercial Contract Review' in r.text
        assets=re.findall(r'(?:src|href)="(/assets/[^\"]+)"',r.text)
        assert len(assets)>=2 and not re.search(r'(?:src|href)="https?://',r.text)
        for path in assets:
            assert (await c.get(path)).status_code==200
        assert (await c.get('/.env')).status_code==404
        assert (await c.get('/corpus/source_manifest.json')).status_code==404
    scenario(check)
