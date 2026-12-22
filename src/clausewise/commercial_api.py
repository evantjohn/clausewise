"""Local commercial workspace adapter; Python engine remains authoritative.

Session-only records are isolated and bounded. No authentication, persistence or
public hosting is implied. The public application is curated-only; it has no enabled provider request path. Ordinary navigation is always local.
"""
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock
from time import monotonic
from uuid import uuid4
import base64

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .demo import profiles, run_demo
from .presentation import PreviewSession, snapshot as review_snapshot
from .engine import ReviewFailure
from .human_review import ReviewRecord, decide, export_record
from .models import Action
from .pdf_adapter import PreparationError
from .preparation import PreparedMatter, list_matters, prepare_matter


class Command(BaseModel):
    model_config = ConfigDict(extra='forbid')
    matter_id: str = Field(min_length=1, max_length=20)
    expected_run_id: str | None
    revision: StrictInt = Field(ge=0)


class AnalysisCommand(Command):
    mode: str = Field(pattern='^(curated|live)$')
    profile: str | None
    confirmed: StrictBool


class CounselCommand(Command):
    unit_id: str = Field(min_length=1, max_length=180)
    action: Action
    reason: str = Field(min_length=1, max_length=4000)


@dataclass
class WorkspaceSession:
    touched: float
    prepared: dict[str, PreparedMatter] = field(default_factory=dict)
    records: dict[str, ReviewRecord] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)
    busy: set[str] = field(default_factory=set)
    loaded_profiles: dict[str, str | None] = field(default_factory=dict)
    accepted_sources: dict[str, PreparedMatter] = field(default_factory=dict)


def document_inventory(p):
    return [{'id': d.document_id, 'filename': d.filename, 'authority': d.authority,
             'kind': 'pdf' if d.pdf else 'png' if d.image else 'docx',
             'pages': [{'number': x.page_number, 'image': bool(x.image), 'warnings': list(x.warnings)}
                       for x in d.pdf.pages] if d.pdf else [],
             'paragraphs': [x[0] for x in d.paragraphs]} for d in p.documents]


def source_payload(p, document_id, page, paragraph):
    d = next((d for d in p.documents if d.document_id == document_id), None)
    if d is None:
        raise HTTPException(404, 'Source is not part of this matter.')
    out = dict(id=d.document_id, filename=d.filename, page=page, paragraph=paragraph,
               text=None, image=None, warnings=[])
    if d.pdf:
        if paragraph is not None or page is None or not 1 <= page <= len(d.pdf.pages):
            raise HTTPException(422, 'Select an existing PDF page without an XML paragraph.')
        part = d.pdf.pages[page-1]
        out.update(text=part.text, warnings=list(part.warnings))
        if part.image:
            out['image'] = 'data:image/png;base64,' + base64.b64encode(part.image.png).decode()
            out['warnings'].append('Prepared page image; interpretation is not independently text-verified.')
    elif d.image:
        if page is not None or paragraph is not None:
            raise HTTPException(422, 'A PNG has no PDF page or XML paragraph.')
        out['image'] = 'data:image/png;base64,' + base64.b64encode(d.image.png).decode()
        out['warnings'] = ['Screenshot interpretation is not independently text-verified.']
    else:
        row = next((r for r in d.paragraphs if r[0] == paragraph), None)
        if row is None or page is not None:
            raise HTTPException(422, 'Select an existing XML paragraph without a PDF page.')
        out.update(original_text=row[1], text=row[2])
    return out


def create_app(*, live_enabled=False):
    if live_enabled:
        raise ValueError('The public demonstration is curated-only; provider requests cannot be enabled.')
    app = FastAPI(title='Commercial Contract Review Workbench', docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])
    sessions: dict[str, WorkspaceSession] = {}
    app.state.sessions = sessions
    lock = RLock()
    catalogue = dict(list_matters())

    @app.middleware('http')
    async def local_origin(request: Request, call_next):
        if request.headers.get('origin') not in {None, 'http://127.0.0.1:5173',
             'http://localhost:5173', 'http://127.0.0.1:8800', 'http://localhost:8800'}:
            return Response('Cross-origin workspace access is not allowed.', status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    def session(key):
        s = sessions.get(key)
        if s is None or monotonic() - s.touched > 3600:
            sessions.pop(key, None)
            raise HTTPException(404, 'Local session expired. Exported files remain yours; reload to start a new session.')
        s.touched = monotonic()
        return s

    def known(mid):
        if mid not in catalogue:
            raise HTTPException(404, 'Unknown showcase matter.')

    def prepared(s, mid):
        known(mid)
        try:
            p = prepare_matter(mid)
        except PreparationError:
            s.errors[mid] = 'Required evidence could not be prepared. No new review or decision was accepted.'
            raise HTTPException(409, s.errors[mid]) from None
        s.prepared[mid] = p
        s.errors.pop(mid, None)
        return p

    def rows(s):
        result = []
        for mid, name in catalogue.items():
            p, r = s.prepared.get(mid), s.records.get(mid)
            result.append(dict(id=mid, customer=name, units=len(p.units) if p else 0,
                supplementary=sum(u.tracker_id is None for u in p.units) if p else 0,
                documents=len(p.documents) if p else 0, state=r.state.model_dump() if r else None,
                origin=r.run.origin if r else None, preparation_error=s.errors.get(mid),
                reviewed=len(r.reviewed_ids) if r else 0, profiles=list(profiles(mid))))
        return result

    def view(s, mid, p):
        r = s.records.get(mid)
        common = dict(matters=rows(s), profiles=list(profiles(mid)), live_enabled=live_enabled,
                      source_inventory=document_inventory(p), preparing=False)
        if r:
            retained = s.accepted_sources[mid]
            sources = {**s.prepared, mid: retained}
            value = review_snapshot(PreviewSession(sources, r, monotonic()))
            value.update(common)
            value['source_inventory'] = document_inventory(retained)
            value['source_current'] = p.fingerprint == r.run.source_fingerprint
            value['profile'] = s.loaded_profiles.get(mid)
            value['notice'] = 'Curated authored demonstration, not observed model performance.' if r.run.origin == 'curated_demo' else 'Live structured assessment; provisional and subject to counsel verification.'
            return value
        return dict(**common, matter=p.matter, units=[vars(u) for u in p.units], policy=p.policy,
                    discrepancies=list(p.discrepancies), preparation_warnings=list(p.warnings),
                    review=None, state=None, actions={}, reviewed_ids=[], events=[], sales_stale=False,
                    revision=0, origin=None, run_id=None, source_fingerprint=p.fingerprint,
                    documents=document_inventory(p), notice='No assessment loaded. Source preparation is not legal analysis.')

    def check_version(s, body):
        known(body.matter_id)
        r = s.records.get(body.matter_id)
        if body.matter_id in s.busy:
            raise HTTPException(409, 'An analysis is already in progress for this matter. No second request was started.')
        if body.expected_run_id != (r.run.run_id if r else None) or body.revision != (len(r.events) if r else 0):
            raise HTTPException(409, 'This review changed. Reload the matter before submitting another command.')
        return r

    @app.get('/api/workspace/health')
    def health():
        return dict(status='ok', mode='local-commercial', live_enabled=live_enabled)

    @app.post('/api/workspace/sessions', status_code=201)
    def begin():
        with lock:
            now = monotonic()
            for key in list(sessions):
                if now - sessions[key].touched > 3600 and not sessions[key].busy:
                    del sessions[key]
            if len(sessions) >= 16:
                raise HTTPException(429, 'Local session limit reached. Restart the adapter to clear session-only records.')
            s = WorkspaceSession(now)
            for mid in catalogue:
                try:
                    prepared(s, mid)
                except HTTPException:
                    pass  # One failed source package must not hide other matters.
            key = str(uuid4())
            sessions[key] = s
            return dict(session_id=key, matters=rows(s), live_enabled=live_enabled)

    @app.get('/api/workspace/register')
    def register(x_workspace_session: str = Header()):
        with lock:
            return dict(matters=rows(session(x_workspace_session)), live_enabled=live_enabled)

    @app.get('/api/workspace/matters/{mid}')
    def matter(mid: str, x_workspace_session: str = Header()):
        with lock:
            s = session(x_workspace_session)
            p = prepared(s, mid)
            return view(s, mid, p)

    @app.post('/api/workspace/analyses')
    def analyse(body: AnalysisCommand, x_workspace_session: str = Header()):
        with lock:
            s = session(x_workspace_session)
            check_version(s, body)
            if not body.confirmed:
                raise HTTPException(422, 'Explicit confirmation is required. No request was started.')
            if body.mode == 'live' and not live_enabled:
                raise HTTPException(403, 'Live analysis is disabled for this local session.')
            p = prepared(s, body.matter_id)  # preflight before configuration or any request
            if body.mode == 'curated' and body.profile not in profiles(body.matter_id):
                raise HTTPException(422, 'Select an available authored demonstration route.')
            if body.mode == 'live' and body.profile is not None:
                raise HTTPException(422, 'Curated route selections cannot enter live analysis.')
            s.busy.add(body.matter_id)
        try:
            run = run_demo(p, body.profile)
            with lock:
                fresh = prepared(s, body.matter_id)
                if fresh.fingerprint != p.fingerprint:
                    raise HTTPException(409, 'Sources changed during analysis. The response was not accepted; the prior record is retained.')
                s.records[body.matter_id] = ReviewRecord(run)
                s.loaded_profiles[body.matter_id] = body.profile
                s.accepted_sources[body.matter_id] = fresh
                return view(s, body.matter_id, fresh)
        except (ReviewFailure, PreparationError, ValueError):
            raise HTTPException(409, 'Review preparation, provider processing or consistency validation failed. The prior record is retained; no retry was made.') from None
        finally:
            with lock:
                s.busy.discard(body.matter_id)

    @app.post('/api/workspace/decisions')
    def decision(body: CounselCommand, x_workspace_session: str = Header()):
        with lock:
            s = session(x_workspace_session)
            r = check_version(s, body)
            if r is None:
                raise HTTPException(409, 'Load a validated assessment before recording a decision.')
            p = prepared(s, body.matter_id)
            if p.fingerprint != r.run.source_fingerprint:
                raise HTTPException(409, 'Sources changed. Revalidate the assessment before recording decisions.')
            try:
                updated = decide(r, body.unit_id, body.action, body.reason, actor='Counsel')
            except ValueError:
                raise HTTPException(422, 'A known amendment, valid action and non-empty rationale are required.') from None
            s.records[body.matter_id] = updated
            return view(s, body.matter_id, p)

    @app.get('/api/workspace/matters/{mid}/export')
    def export(mid: str, x_workspace_session: str = Header()):
        with lock:
            s = session(x_workspace_session)
            known(mid)
            r = s.records.get(mid)
            if r is None:
                raise HTTPException(409, 'No assessment record exists for this matter.')
            return Response(export_record(r), media_type='application/json',
                headers={'Content-Disposition': f'attachment; filename="{mid}-review.json"'})

    @app.get('/api/workspace/matters/{mid}/sources/{document_id}')
    def source(mid: str, document_id: str, page: int | None = None, paragraph: int | None = None,
               x_workspace_session: str = Header()):
        with lock:
            s = session(x_workspace_session)
            p = prepared(s, mid)
            r = s.records.get(mid)
            if r and p.fingerprint != r.run.source_fingerprint:
                raise HTTPException(409, 'Source version changed. Original citations cannot be presented as verified against the new source; replace the assessment first.')
            return source_payload(p, document_id, page, paragraph)

    dist = Path(__file__).resolve().parents[2] / 'design-preview/dist'
    if (dist / 'assets').is_dir():
        app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

    @app.get('/')
    def index():
        if not (dist / 'index.html').is_file():
            return Response('Build the local frontend first: npm --prefix design-preview run build', status_code=503)
        return FileResponse(dist / 'index.html')

    return app


app = create_app()


if __name__ == '__main__':
    import argparse
    import uvicorn
    parser = argparse.ArgumentParser(description='Local-only commercial contract review workbench')
    options = parser.parse_args()
    uvicorn.run(create_app(), host='127.0.0.1', port=8800)
