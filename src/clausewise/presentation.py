"""Presentation projection only; negotiating and approval logic stays in the engine."""
from dataclasses import dataclass
from time import monotonic
from .preparation import PreparedMatter
from .human_review import ReviewRecord

@dataclass
class PreviewSession:
    prepared: dict[str, PreparedMatter]
    record: ReviewRecord
    touched: float


def snapshot(session):
    record = session.record
    rows=[]
    for mid,p in session.prepared.items():
        active=mid==record.run.matter_id
        rows.append({'id':mid,'customer':p.matter['customer'],'units':len(p.units),
                     'supplementary':sum(u.tracker_id is None for u in p.units),
                     'documents':len(p.documents),'state':record.state.model_dump() if active else None,
                     'origin':record.run.origin if active else None})
    p=session.prepared[record.run.matter_id]
    return {'matters':rows,'matter':p.matter,'units':[vars(u) for u in p.units],
            'policy':p.policy,'discrepancies':p.discrepancies,'preparation_warnings':p.warnings,
            'review':record.run.review.model_dump(),'state':record.state.model_dump(),
            'actions':record.actions,'reviewed_ids':sorted(record.reviewed_ids),'events':[vars(e) for e in record.events],
            'sales_stale':record.sales_stale,'revision':len(record.events),'origin':record.run.origin,
            'run_id':record.run.run_id,'source_fingerprint':record.run.source_fingerprint,
            'documents':[{'id':d.document_id,'filename':d.filename,'pages':len(d.pdf.pages) if d.pdf else None,
                          'kind':'pdf' if d.pdf else 'png' if d.image else 'docx'} for d in p.documents],
            'notice':'Private design prototype. This is a curated authored assessment, not an observed model result. Ephemeral session records are not formal approvals.'}

