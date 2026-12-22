"""Deterministic structural, citation and route checks, not a legal reasoner."""
from datetime import date
import re
from .models import Citation, ReviewResponse, ReviewState
from .preparation import PreparedMatter
from .pdf_adapter import verify_quote


class ConsistencyError(ValueError):
    pass


def normal(text): return ' '.join(text.split())


def check_citation(c: Citation, prepared: PreparedMatter):
    docs={d.document_id:d for d in prepared.documents}
    if c.document_id not in docs: raise ConsistencyError('Citation refers to an unavailable document.')
    d=docs[c.document_id]
    if c.kind=='pdf_text':
        if c.paragraph is not None or not d.pdf or not verify_quote(d.pdf,c.document_id,c.page,c.quote or ''):
            raise ConsistencyError(f'{c.document_id}: quotation does not match the stated PDF page.')
    elif c.kind=='docx_text':
        paragraphs={n:(a,b) for n,a,b in d.paragraphs}
        if c.page is not None or c.paragraph not in paragraphs or not c.quote or not any(normal(c.quote) in normal(t) for t in paragraphs[c.paragraph]):
            raise ConsistencyError(f'{c.document_id}: quotation does not match the stated XML paragraph.')
    else:
        if c.quote is not None or c.paragraph is not None or not c.observation:
            raise ConsistencyError('Image interpretations need observations, never text-verified quotations.')
        if not any(i.source.document_id==c.document_id and i.page_number==c.page for i in prepared.images):
            raise ConsistencyError('Image citation has no corresponding attachment/page.')
    if c.kind!='image_interpretation' and c.observation is not None:
        raise ConsistencyError('Text citations must use quotations, not image observations.')


def _coverage(actual, expected, label):
    if len(actual)!=len(set(actual)) or set(actual)!=set(expected):
        raise ConsistencyError(f'{label}: missing, duplicate or unexpected coverage.')


def aggregate(review: ReviewResponse, progress='not_started', actions=None, extra_warnings=()):
    actions=actions or {u.unit_id:u.action for u in review.units}
    pending=sorted({a.authority for u in review.units for a in u.approvals if a.state=='pending'})
    warnings=list(extra_warnings)
    blocked=bool(pending)
    negotiate=False;escalate=bool(pending)
    image_gaps=any(i.readability!='readable' for i in review.images) or any(d.state!='reviewed' for d in review.documents)
    for u in review.units:
        action=actions[u.unit_id]
        escalate |= action=='escalate'
        negotiate |= action in ('counter','reject')
        unresolved=any(c.state!='met' for c in u.conditions)
        if unresolved: blocked=True
        if actions[u.unit_id]!=u.action:
            warnings.append(f'{u.unit_id}: changed action requires route revalidation; original approvals and response terms are retained.')
        if action=='accept' and (u.classification in ('outside_playbook','non_negotiable') or unresolved or u.action!='accept'):
            warnings.append(f'{u.unit_id}: Accept does not validate a different route, resolve a policy conflict or grant approval.')
            escalate=True;blocked=True
    if image_gaps:
        warnings.append('Some evidence is partial/unreadable; image interpretation is not independently text-verified.')
        negotiate=True  # never full readiness with unresolved document review
    status='escalate' if escalate else 'negotiate' if negotiate else 'ready_to_sign'
    return ReviewState(provisional_status=status,evidence_completeness='blocked' if blocked else 'qualified' if image_gaps else 'complete',human_review_progress=progress,pending_approvals=tuple(pending),warnings=tuple(warnings))


def validate_review(review: ReviewResponse, prepared: PreparedMatter) -> ReviewState:
    if review.matter_id!=prepared.matter['matter_id']: raise ConsistencyError('Wrong matter identifier.')
    from .commercial_checks import verify_pricing
    units={u.unit_id:u for u in prepared.units}
    docs={d.document_id:d for d in prepared.documents}
    rules={r['rule_id']:r for r in prepared.policy['rules']}
    _coverage([u.unit_id for u in review.units],units,'Assessment units')
    _coverage([d.document_id for d in review.documents],docs,'Documents')
    _coverage([(i.document_id,i.page) for i in review.images],[(i.source.document_id,i.page_number) for i in prepared.images],'Image pages')
    img={(i.document_id,i.page):i for i in review.images}
    for d in review.documents:
        pages=[i for i in review.images if i.document_id==d.document_id]
        if any(i.readability!='readable' for i in pages) and d.state=='reviewed':
            raise ConsistencyError('An unreadable/partial image cannot be represented as a fully reviewed document.')
    package_keys=set()
    for u in review.units:
        original=units[u.unit_id]
        verify_pricing(u.price_years,prepared,accepting=u.action=='accept')
        if original.clause_ref=='12.1' and u.action=='accept' and u.route_id=='PRICE-OVER10-TO20' and not u.price_years:
            raise ConsistencyError('Accepted discount fallback requires explicit year-specific financial checks.')
        if not u.rule_ids or len(set(u.rule_ids))!=len(u.rule_ids) or any(r not in rules for r in u.rule_ids):
            raise ConsistencyError(f'{u.unit_id}: identifiable, unique policy rules are required.')
        applicable=[rules[r] for r in u.rule_ids]
        # A cross-clause rule may explain a protective baseline response, but it
        # must not lend its fallback/approval powers to a different clause.
        routes={a['route_id']:a for r in applicable if original.clause_ref in r['clause_refs'] for a in r['supported_alternatives']}
        if u.route_id not in {'STANDARD','REJECT',*routes}: raise ConsistencyError(f'{u.unit_id}: unsupported negotiating route.')
        if u.classification=='non_negotiable' and u.action not in ('counter','reject'):
            raise ConsistencyError(f'{u.unit_id}: prohibited terms must be countered or rejected, not authorised by escalation.')
        if u.action=='accept' and u.classification in ('outside_playbook','non_negotiable'):
            raise ConsistencyError(f'{u.unit_id}: unsupported acceptance.')
        if u.action=='reject' and (u.route_id!='REJECT' or u.approvals):
            raise ConsistencyError(f'{u.unit_id}: rejection cannot carry an approval route.')
        if u.route_id=='REJECT' and u.action!='reject': raise ConsistencyError('REJECT route requires Reject action.')
        if u.action=='counter':
            if not u.counter_language or normal(u.counter_language)==normal(original.proposed):
                raise ConsistencyError(f'{u.unit_id}: a counter must change the proposed wording.')
            if u.route_id=='STANDARD' and normal(u.counter_language)!=normal(original.original):
                raise ConsistencyError(f'{u.unit_id}: standard counter must restore authoritative baseline wording; use an evidenced fallback for other terms.')
        elif u.counter_language is not None:
            raise ConsistencyError('Only a Counter action can carry counter-language; escalation terms remain conditional in response_terms.')
        if u.action=='accept' and u.route_id=='STANDARD' and u.classification!='within_standard':
            raise ConsistencyError('Fallback acceptance must identify its policy route.')
        conditions=[] if u.route_id in ('STANDARD','REJECT') else routes[u.route_id]['eligibility_conditions']
        _coverage([c.policy_condition for c in u.conditions],conditions,f'{u.unit_id} route conditions')
        for c in u.conditions:
            if c.state=='met' and not c.evidence: raise ConsistencyError('A met condition needs source evidence.')
        if u.action in ('accept','counter') and any(c.state!='met' for c in u.conditions):
            raise ConsistencyError(f'{u.unit_id}: missing, unmet or unverified fallback conditions.')
        required=[] if u.route_id in ('STANDARD','REJECT') else routes[u.route_id]['required_approvals']
        _coverage([a.authority for a in u.approvals],required,f'{u.unit_id} selected-route approvals')
        for a in u.approvals:
            if a.customer!=prepared.matter['customer']: raise ConsistencyError('Approval scope names the wrong customer.')
            if a.state=='satisfied':
                try: valid=date.fromisoformat(a.valid_until or '')>=date.fromisoformat(prepared.matter['reference_date'])
                except ValueError: valid=False
                if not valid or not a.evidence: raise ConsistencyError('Satisfied approval needs current validity and source evidence.')
                if any(c.kind=='image_interpretation' and img[(c.document_id,c.page)].readability!='readable' for c in a.evidence):
                    raise ConsistencyError('Unreadable or partial images cannot establish satisfied approval.')
                kind={'FINANCE':'finance_decision','SERVICE_OWNER':'service_owner_decision'}[a.authority]
                decisions=[c for c in a.evidence if docs.get(c.document_id) and docs[c.document_id].authority==kind]
                text=' '.join(c.quote or c.observation or '' for c in decisions).lower()
                if a.customer.lower() not in text or not re.search(r'\b(approves|grants)\b',text):
                    raise ConsistencyError('A satisfied approval must cite a customer-specific affirmative decision from the appropriate decision source, not capability or Sales.')
                expiry=date.fromisoformat(a.valid_until)
                expiry_text=f'{expiry.day} {expiry.strftime("%B %Y")}'.lower()
                if expiry_text not in text and a.valid_until not in text:
                    raise ConsistencyError('Approval validity must be present in the cited decision text.')
            if a.state=='pending' and u.action=='accept': raise ConsistencyError('Pending approval cannot support Accept.')
        if u.action=='escalate' and not u.approvals and not any(c.state!='met' for c in u.conditions):
            raise ConsistencyError('Escalation must identify unresolved route facts or an actual approval dependency.')
        if u.commercial_terms:
            package_keys.add((u.commercial_terms.package,u.commercial_terms.configuration,u.commercial_terms.variation))
            if u.route_id=='SLA-PREMIUM-9995' and u.commercial_terms.package!='Premium': raise ConsistencyError('Premium commitment requires matching Premium commercial terms.')
        if original.clause_ref=='12.1' and u.action!='reject' and not u.commercial_terms:
            raise ConsistencyError('Pricing routes require an explicit coherent commercial variation.')
        if not u.evidence: raise ConsistencyError('Each assessment needs evidence.')
        if not any(c.kind=='docx_text' and c.document_id==original.document_id and c.paragraph==original.paragraph for c in u.evidence):
            raise ConsistencyError('Each assessment must cite its authoritative DOCX amendment.')
        citations=list(u.evidence)+[e for c in u.conditions for e in c.evidence]+[e for a in u.approvals for e in a.evidence]
        for c in citations:
            check_citation(c,prepared)
            if u.action=='accept' and c.kind=='image_interpretation' and img[(c.document_id,c.page)].readability!='readable':
                raise ConsistencyError('Unreadable evidence cannot support acceptance.')
    if len(package_keys)>1: raise ConsistencyError('Incoherent package/price/service routes; use one complete commercial variation.')
    for f in review.findings:
        if not f.evidence or not set(f.affected_units).issubset(units): raise ConsistencyError('Matter findings need valid source and unit references.')
        for c in f.evidence: check_citation(c,prepared)
    for uid in [u.unit_id for u in prepared.units if not u.tracker_id or any(u.unit_id in x for x in prepared.discrepancies)]:
        if not any(f.category=='source_discrepancy' and uid in f.affected_units for f in review.findings):
            raise ConsistencyError('Supplementary/tracker discrepancies must appear in matter-level findings.')
    state=aggregate(review)
    if review.proposed_status!=state.provisional_status: raise ConsistencyError('Proposed status disagrees with conservative aggregation.')
    return state
