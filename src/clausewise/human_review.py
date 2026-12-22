"""Append-only session decisions. No action grants an approval or edits AI prose."""
from dataclasses import dataclass,replace
from datetime import datetime,timezone
import json
from .engine import ReviewRun
from .models import Action
from .validation import aggregate


@dataclass(frozen=True)
class CounselEvent:
    unit_id: str
    action: str
    reason: str
    actor: str
    timestamp: str


@dataclass(frozen=True)
class ReviewRecord:
    run: ReviewRun
    events: tuple[CounselEvent,...]=()

    @property
    def actions(self):
        actions={u.unit_id:u.action for u in self.run.review.units}
        for event in self.events: actions[event.unit_id]=event.action
        return actions

    @property
    def reviewed_ids(self): return {e.unit_id for e in self.events}

    @property
    def sales_stale(self):
        original={u.unit_id:u.action for u in self.run.review.units}
        return any(e.action!=original[e.unit_id] for e in self.events)

    @property
    def state(self):
        progress='reviewed' if len(self.reviewed_ids)==len(self.run.review.units) else 'in_progress' if self.events else 'not_started'
        warnings=('Original Sales draft is outdated. Counsel actions do not regenerate the model summary, rationale, counter-language or route approvals.',) if self.sales_stale else ()
        return aggregate(self.run.review,progress,self.actions,warnings)


def decide(record: ReviewRecord, unit_id: str, action: str, reason: str, actor='Counsel') -> ReviewRecord:
    if unit_id not in record.actions or action not in ('accept','counter','escalate','reject'):
        raise ValueError('A known unit and one of the four counsel actions are required.')
    if not reason.strip() or not actor.strip(): raise ValueError('Record a reviewer and reason before saving a decision.')
    event=CounselEvent(unit_id,action,reason.strip(),actor.strip(),datetime.now(timezone.utc).isoformat())
    return replace(record,events=record.events+(event,))


def export_record(record: ReviewRecord):
    # Only explicit bounded fields; no local paths, keys, environment or request headers.
    r=record.run
    return json.dumps({'format':'clausewise-review-record-1','run_id':r.run_id,'matter_id':r.matter_id,'origin':r.origin,
        'model':r.model,'created_at':r.created_at,'source_fingerprint':r.source_fingerprint,'prompt_version':r.prompt_version,
        'context_digest':r.context_digest,'original_response':json.loads(r.original_json),
        'counsel_events':[vars(e) for e in record.events],'effective_actions':record.actions,'state':record.state.model_dump(),
        'original_sales_draft_outdated':record.sales_stale,'notice':'Provisional synthetic-data review. Counsel actions do not grant formal approval or establish execution readiness. Session records are not an authenticated enterprise audit trail.'},indent=2)
