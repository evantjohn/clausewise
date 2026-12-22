import copy,json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import pytest
from pydantic import ValidationError
from clausewise.preparation import prepare_matter,list_matters,DEFAULT_CORPUS,read_docx
from clausewise.pdf_adapter import PreparationError
from clausewise.models import ReviewResponse,Citation,PriceYear
from clausewise.engine import accept_response,build_context,run_live,ReviewFailure
from clausewise.demo import run_demo,profiles,DEMO_ROOT
from clausewise.human_review import ReviewRecord,decide,export_record
from clausewise.validation import validate_review,ConsistencyError
from clausewise.commercial_checks import verify_pricing
from clausewise.session import Workspace,navigate,select_matter,new_analysis

IDS=[f'D-{n:02}' for n in range(1,9)]

@pytest.fixture(scope='module')
def prepared():return {mid:prepare_matter(mid) for mid in IDS}


def raw(mid,profile=None):
    return json.loads((DEMO_ROOT/f'{mid}--{profile or profiles(mid)[0]}.json').read_text())


def rejected(data,p,match=None):
    with pytest.raises((ConsistencyError,ValidationError),match=match):
        validate_review(ReviewResponse.model_validate(data),p)


@pytest.mark.parametrize('mid,units,images',[('D-01',4,0),('D-02',6,1),('D-03',4,0),('D-04',2,0),('D-05',3,1),('D-06',3,0),('D-07',3,4),('D-08',5,0)])
def test_runtime_preparation_covers_all_authoritative_units(mid,units,images,prepared):
    p=prepared[mid];assert len(p.units)==units and len(p.images)==images
    assert len({d.document_id for d in p.documents})==len(p.documents)
    assert len({u.unit_id for u in p.units})==units
    assert all(u.original!=u.proposed for u in p.units)


@pytest.mark.parametrize('mid',IDS)
def test_context_is_full_but_has_no_evaluator_answers_or_absolute_paths(mid,prepared,monkeypatch):
    original=Path.read_text
    def guarded(path,*args,**kwargs):
        assert '/evaluation/' not in str(path)
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',guarded)
    p=prepare_matter(mid);context=build_context(p);run=run_demo(p)
    content=json.loads(context.text)
    assert len(content['documents'])==len(p.documents) and len(content['authoritative_units'])==len(p.units)
    assert 'acceptable_routes' not in context.text and 'expected_classification' not in context.text
    assert '/Users/' not in context.text and str(DEFAULT_CORPUS) not in context.text
    assert run.origin=='curated_demo'


@pytest.mark.parametrize('mid',IDS)
def test_curated_profiles_use_same_runtime_validation(mid,prepared):
    for profile in profiles(mid):
        run=run_demo(prepared[mid],profile)
        assert run.state==validate_review(run.review,prepared[mid])
        assert json.loads(run.original_json)==raw(mid,profile)
        with pytest.raises(ValidationError):run.review.matter_id='changed'


@pytest.mark.parametrize('field',['units','documents','images'])
def test_missing_or_duplicate_coverage_is_rejected(field,prepared):
    for duplicate in [False,True]:
        data=raw('D-07');value=data[field]
        data[field]=value+[value[0]] if duplicate else value[1:]
        rejected(data,prepared['D-07'],'coverage')


def test_supplementary_units_and_tracker_truncation_cannot_disappear(prepared):
    p=prepared['D-08'];assert len(p.discrepancies)==2
    extra=next(u for u in p.units if u.tracker_id is None)
    assert extra.unit_id=='DOCX:D08-MARKUP:p7:16.3'
    assert 'financial disputes' in next(u.proposed for u in p.units if u.unit_id=='D08-R4')
    data=raw('D-08');data['findings']=[f for f in data['findings'] if f['category']!='source_discrepancy']
    rejected(data,p,'discrepancies')


@pytest.mark.parametrize('change',['page','quote','document','paragraph','image_quote','png_page'])
def test_citation_location_and_type_are_strict(change,prepared):
    data=raw('D-03');p=prepared['D-03']
    citation=next(c for c in data['units'][0]['evidence'] if c['kind']=='pdf_text')
    if change=='page':citation['page']=99
    if change=='quote':citation['quote']='not actually present'
    if change=='document':citation['document_id']='D08-FIN'
    if change=='paragraph':data['units'][0]['evidence'][0]['paragraph']=1
    if change in ('image_quote','png_page'):
        data=raw('D-02');p=prepared['D-02'];c=next(e for f in data['findings'] for e in f['evidence'] if e['kind']=='image_interpretation')
        if change=='image_quote':c['quote']='fabricated OCR'
        else:c['page']=1
    rejected(data,p)


def test_boolean_page_number_is_not_accepted_as_page_one():
    with pytest.raises(ValidationError):Citation(document_id='x',kind='pdf_text',page=True,paragraph=None,quote='x',observation=None)


def test_nonnegotiable_cannot_be_escalated_with_waiver_approvals(prepared):
    data=raw('D-05');u=data['units'][2];u['action']='escalate';u['route_id']='SLA-PREMIUM-9995'
    u['approvals']=[dict(authority='SERVICE_OWNER',state='pending',customer=prepared['D-05'].matter['customer'],scope='waive guarantee',valid_until=None,evidence=[])]
    rejected(data,prepared['D-05'],'prohibited terms')


def test_unchanged_counter_and_fake_standard_counter_rejected(prepared):
    for wording in [prepared['D-05'].units[0].proposed,'An unrelated unsupported promise.']:
        data=raw('D-05');data['units'][0]['counter_language']=wording;rejected(data,prepared['D-05'])


def test_route_approvals_are_derived_from_policy_not_model_roles(prepared):
    data=raw('D-08','standard_protected');u=data['units'][0]
    u['approvals']=[dict(authority='FINANCE',state='pending',customer=prepared['D-08'].matter['customer'],scope='abandoned Premium route',valid_until=None,evidence=[])]
    rejected(data,prepared['D-08'],'selected-route approvals')
    data=raw('D-03');data['units'][0]['approvals']=[]
    rejected(data,prepared['D-03'],'selected-route approvals')


def test_satisfied_approval_needs_current_customer_scope_and_source_decision(prepared):
    for mode in ['expired','wrong_customer','no_source','capability']:
        data=raw('D-03');a=data['units'][0]['approvals'][0]
        if mode=='expired':a['valid_until']='2026-01-01'
        if mode=='wrong_customer':a['customer']='Someone Else Ltd'
        if mode=='no_source':a['evidence']=[]
        if mode=='capability':a['evidence']=[next(c for c in data['units'][0]['evidence'] if c['document_id']=='D03-TECH')]
        rejected(data,prepared['D-03'])


def test_all_fallback_conditions_required_and_accept_cannot_have_unknowns(prepared):
    for mode in ['omit','unknown','no_evidence']:
        data=raw('D-03');u=data['units'][0]
        if mode=='omit':u['conditions']=[]
        if mode=='unknown':u['conditions'][0]['state']='unknown'
        if mode=='no_evidence':u['conditions'][0]['evidence']=[]
        rejected(data,prepared['D-03'])


def test_readable_technical_evidence_cannot_cure_obscured_approval(prepared):
    data=raw('D-07');data['proposed_status']='ready_to_sign'
    rejected(data,prepared['D-07'])
    data=raw('D-07');d=next(d for d in data['documents'] if d['document_id']=='D07-SVC-SCAN');d['state']='reviewed'
    rejected(data,prepared['D-07'],'unreadable/partial')
    run=run_demo(prepared['D-07']);assert run.state.evidence_completeness=='blocked'
    assert run.review.units[2].action=='accept' # unrelated housekeeping remains supportable


def test_coupled_alternative_packages_cannot_be_mixed(prepared):
    data=raw('D-08','premium_protected');other=raw('D-08','standard_protected')
    data['units'][0]=other['units'][0]
    rejected(data,prepared['D-08'],'Incoherent')


def test_failed_validation_preserves_parsed_original_without_acceptance(prepared):
    data=raw('D-01');data['units'].pop()
    with pytest.raises(ReviewFailure) as e:accept_response(prepared['D-01'],data,origin='live',model='mock')
    assert json.loads(e.value.original_json)==data


def test_live_transport_exactly_one_call_has_no_path_or_evaluator_leak(prepared):
    calls=[]
    class Client:
        def __init__(self,**kwargs):assert kwargs==dict(api_key='test-placeholder',timeout=120,max_retries=0);self.responses=self
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def parse(self,**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(status='completed',output_parsed=ReviewResponse.model_validate(raw('D-07')))
    r=run_live(prepared['D-07'],api_key='test-placeholder',model='mock',confirmed=True,client_factory=Client)
    assert r.origin=='live' and len(calls)==1 and calls[0]['store'] is False
    content=calls[0]['input'][0]['content']
    assert sum(c['type']=='input_image' for c in content)==4
    assert 'page 1' in str(content) and 'page 3' in str(content)
    assert 'expected_classification' not in str(content) and '/Users/' not in str(content)


@pytest.mark.parametrize('mode',['missing_config','unconfirmed','provider_failure','refusal','incomplete','schema_failure'])
def test_live_failure_never_retries_or_exposes_provider_body(mode,prepared):
    calls=[]
    class Client:
        def __init__(self,**kwargs):self.responses=self
        def __enter__(self):return self
        def __exit__(self,*a):pass
        def parse(self,**kwargs):
            calls.append(1)
            if mode=='provider_failure':raise RuntimeError('PRIVATE_PROVIDER_BODY')
            if mode=='schema_failure':raise ValueError('RAW_SCHEMA_VALUE')
            return SimpleNamespace(status='incomplete' if mode=='incomplete' else 'completed',output_parsed=None)
    with pytest.raises(ReviewFailure) as e:
        run_live(prepared['D-01'],api_key='' if mode=='missing_config' else 'test-placeholder',model='mock',confirmed=mode!='unconfirmed',client_factory=Client)
    assert len(calls)==(0 if mode in ('missing_config','unconfirmed') else 1)
    assert 'PRIVATE_PROVIDER_BODY' not in str(e.value) and 'RAW_SCHEMA_VALUE' not in str(e.value)


@pytest.mark.parametrize('mid',IDS)
@pytest.mark.parametrize('action',['accept','counter','escalate','reject'])
def test_every_unit_supports_counsel_actions_without_mutating_original(mid,action,prepared):
    original=ReviewRecord(run_demo(prepared[mid]));before=original.run.original_json
    record=original
    for u in original.run.review.units:record=decide(record,u.unit_id,action,'Counsel test decision')
    assert record.state.human_review_progress=='reviewed' and record.run.original_json==before
    assert all(a==action for a in record.actions.values()) and original.events==()
    assert set(original.state.pending_approvals)<=set(record.state.pending_approvals)
    if action=='accept' and any(u.action!='accept' for u in original.run.review.units):assert record.state.provisional_status!='ready_to_sign'
    if record.sales_stale:assert record.run.review.sales_summary==original.run.review.sales_summary
    exported=json.loads(export_record(record));assert exported['original_response']==json.loads(before)
    assert exported['origin']=='curated_demo' and 'api_key' not in exported


def test_navigation_preserves_record_but_matter_and_analysis_reset(prepared):
    r=ReviewRecord(run_demo(prepared['D-01']));w=Workspace(page='workbench',record=decide(r,r.run.review.units[0].unit_id,'counter','Reconsider'))
    assert navigate(navigate(w,'home'),'workbench')==w
    assert select_matter(w,'D-01')==w
    assert select_matter(w,'D-02').record is None and new_analysis(w).record is None


def test_financial_check_handles_inclusive_threshold_and_failing_year(prepared):
    years=run_demo(prepared['D-03']).review.units[1].price_years
    verify_pricing(years,prepared['D-03'],accepting=True)
    bad=years[0].model_copy(update={'direct_cost':'30000'})
    with pytest.raises(ConsistencyError,match='failing committed year'):verify_pricing((years[0],bad.model_copy(update={'period':'Other year'})),prepared['D-03'],accepting=True)
    with pytest.raises(ConsistencyError,match='rounding'):verify_pricing((years[0].model_copy(update={'net_charge':'1'}),),prepared['D-03'])
    with pytest.raises(ConsistencyError):verify_pricing((years[0].model_copy(update={'net_charge':'NaN'}),),prepared['D-03'])

@pytest.mark.parametrize('mode',['missing_file','bad_hash','missing_tracker_change','duplicate_tracker','duplicate_source','unsafe_path'])
def test_runtime_preflight_rejects_incomplete_or_ambiguous_sources(tmp_path,mode):
    import shutil
    root=tmp_path/'corpus';shutil.copytree(DEFAULT_CORPUS,root)
    mpath=root/'matters/D-03/matter.json';m=json.loads(mpath.read_text())
    manifest_path=root/'source_manifest.json';manifest=json.loads(manifest_path.read_text())
    if mode=='missing_file':(root/'sources/D03-MARKUP.docx').unlink()
    if mode=='bad_hash':(root/'sources/D03-MARKUP.docx').write_bytes(b'changed')
    if mode=='missing_tracker_change':m['tracker'][0]['clause_ref']='999.1'
    if mode=='duplicate_tracker':m['tracker'].append(m['tracker'][0])
    if mode=='duplicate_source':manifest['sources'].append(manifest['sources'][0])
    if mode=='unsafe_path':next(s for s in manifest['sources'] if s['document_id']=='D03-MARKUP')['path']='../outside.docx'
    mpath.write_text(json.dumps(m));manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(PreparationError):prepare_matter('D-03',root)


def test_unsupported_table_and_nested_revisions_are_not_silently_consumed(tmp_path):
    from zipfile import ZipFile
    for body in [
        '<w:tbl><w:tr><w:tc><w:p><w:ins><w:r><w:t>11.1 changed</w:t></w:r></w:ins></w:p></w:tc></w:tr></w:tbl>',
        '<w:p><w:ins><w:del><w:r><w:delText>11.1 old</w:delText></w:r></w:del></w:ins></w:p>',
        '<w:p><w:pPr><w:rPr><w:del/></w:rPr></w:pPr><w:r><w:t>11.1 text</w:t></w:r></w:p>']:
        path=tmp_path/'unsupported.docx'
        with ZipFile(path,'w') as z:z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+body+'</w:body></w:document>')
        with pytest.raises(PreparationError):read_docx(path)


def test_documented_source_kind_blocks_capability_sentence_mentioning_approval(prepared):
    data=raw('D-03')
    doc=next(d for d in prepared['D-03'].documents if d.document_id=='D03-TECH')
    quote=doc.pdf.pages[0].text
    data['units'][0]['approvals'][0]['evidence']=[dict(document_id='D03-TECH',kind='pdf_text',page=1,paragraph=None,quote=quote,observation=None)]
    rejected(data,prepared['D-03'],'appropriate decision source')


def test_adding_secondary_rules_cannot_lend_fallback_authority_to_prohibited_clause(prepared):
    data=raw('D-08');u=data['units'][2]
    u.update(action='counter',route_id='SLA-PREMIUM-9995',counter_language='Credits and monetary damages both apply, with revised wording.',rule_ids=['MW-CREDIT-01','MW-SLA-01'])
    u['approvals']=copy.deepcopy(data['units'][1]['approvals'])
    u['conditions']=copy.deepcopy(data['units'][1]['conditions'])
    rejected(data,prepared['D-08'],'unsupported negotiating route')


def test_malformed_policy_fails_locally_before_context_or_model(tmp_path):
    import shutil
    root=tmp_path/'corpus';shutil.copytree(DEFAULT_CORPUS,root)
    (root/'policy/policy.json').write_text('{"policy_version":"MW-2027.1"}')
    with pytest.raises(PreparationError,match='Policy metadata is incomplete'):prepare_matter('D-01',root)
