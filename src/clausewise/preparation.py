"""Local, read-only source preparation. Never reads evaluator specifications."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
from .pdf_adapter import PreparationError, ImageEvidence, PreparedPDF, prepare_pdf, prepare_png, check_image_budget

DEFAULT_CORPUS = Path(__file__).resolve().parents[2] / 'releases/MW-2027.2/corpus'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


@dataclass(frozen=True)
class Amendment:
    unit_id: str
    tracker_id: str | None
    clause_ref: str
    original: str
    proposed: str
    document_id: str
    paragraph: int


@dataclass(frozen=True)
class Document:
    document_id: str
    filename: str
    digest: str
    authority: str = 'unspecified'
    pdf: PreparedPDF | None = None
    image: ImageEvidence | None = None
    paragraphs: tuple[tuple[int, str, str], ...] = ()


@dataclass(frozen=True)
class PreparedMatter:
    matter_json: str
    policy_json: str
    units: tuple[Amendment, ...]
    documents: tuple[Document, ...]
    warnings: tuple[str, ...]
    discrepancies: tuple[str, ...]

    @property
    def matter(self): return json.loads(self.matter_json)

    @property
    def policy(self): return json.loads(self.policy_json)

    @property
    def images(self):
        return tuple(i for d in self.documents for i in
                     ([d.image] if d.image else [p.image for p in d.pdf.pages if p.image] if d.pdf else []))

    @property
    def fingerprint(self):
        payload = self.matter_json + self.policy_json + ''.join(d.document_id + d.digest for d in self.documents)
        return sha256(payload.encode()).hexdigest()


def _json(path):
    try: return json.loads(path.read_text())
    except (OSError, ValueError) as exc: raise PreparationError('Required corpus metadata cannot be read.') from exc


def _list_matters(corpus=DEFAULT_CORPUS):
    root = Path(corpus).resolve()
    env = _json(root / 'environment.json')
    result = []
    for mid in env['current_matters']:
        if not re.fullmatch(r'D-\d{2}', mid): raise PreparationError('Invalid matter identifier.')
        m = _json(root / 'matters' / mid / 'matter.json')
        result.append((mid, m['customer']))
    if len({x[0] for x in result}) != len(result): raise PreparationError('Duplicate matter identifier.')
    return tuple(result)


def _word_text(node, proposed):
    if node.tag == W + ('del' if proposed else 'ins'): return ''
    if node.tag in (W + 't', W + 'delText'): return node.text or ''
    if node.tag == W + 'tab': return '\t'
    if node.tag == W + 'br': return '\n'
    return ''.join(_word_text(c, proposed) for c in node)


def read_docx(path):
    try:
        with ZipFile(path) as z:
            infos = z.infolist()
            if len({i.filename for i in infos}) != len(infos) or sum(i.file_size for i in infos) > 16 * 1024**2:
                raise PreparationError('DOCX archive is ambiguous or exceeds the preparation limit.')
            tree = ET.fromstring(z.read('word/document.xml'))
            for info in infos:
                if info.filename.startswith('word/') and info.filename.endswith('.xml') and info.filename != 'word/document.xml':
                    other = ET.fromstring(z.read(info.filename))
                    if any(n.tag in (W+'ins', W+'del', W+'moveFrom', W+'moveTo') for n in other.iter()):
                        raise PreparationError('Unsupported revisions outside the main DOCX body.')
        body = tree.find(W + 'body')
        if body is None: raise PreparationError('DOCX body missing.')
        unsupported = {'moveFrom','moveTo','moveFromRangeStart','moveToRangeStart','fldSimple','fldChar','altChunk','txbxContent','vanish'}
        if any(n.tag in {W+t for t in unsupported} for n in tree.iter()):
            raise PreparationError('Unsupported DOCX move, field, hidden or nested content; manual reconciliation required.')
        all_paras = list(body.iter(W+'p')); direct = list(body.findall(W+'p'))
        if len(all_paras) != len(direct): raise PreparationError('Nested/table DOCX content requires manual reconciliation.')
        paragraphs=[]; changed=[]
        for index,p in enumerate(direct,1):
            if any(n.tag in (W+'ins',W+'del') for prop in p.findall(W+'pPr') for n in prop.iter()):
                raise PreparationError('Unsupported paragraph-mark revision.')
            for revision in p.iter():
                if revision.tag in (W+'ins',W+'del') and any(x.tag in (W+'ins',W+'del') for x in list(revision.iter())[1:]):
                    raise PreparationError('Nested revisions require manual reconciliation.')
            old,new=_word_text(p,False),_word_text(p,True)
            paragraphs.append((index,old,new))
            if old!=new:
                a,b=re.match(r'^(\d+(?:\.\d+)+)\s+(.*)$',old,re.S),re.match(r'^(\d+(?:\.\d+)+)\s+(.*)$',new,re.S)
                if not a or not b or a[1]!=b[1]: raise PreparationError('Unnumbered or renumbered amendment cannot be safely mapped.')
                changed.append((index,a[1],a[2],b[2]))
        if not changed: raise PreparationError('No supported authoritative amendments found.')
        return tuple(paragraphs),tuple(changed)
    except PreparationError: raise
    except (OSError,BadZipFile,KeyError,ET.ParseError,ValueError) as exc:
        raise PreparationError('DOCX preparation failed; authoritative coverage is incomplete.') from exc


def _prepare_matter(matter_id: str, corpus=DEFAULT_CORPUS) -> PreparedMatter:
    root=Path(corpus).resolve()
    if matter_id not in dict(list_matters(root)): raise PreparationError('Matter is not in the selected corpus.')
    matter=_json(root/'matters'/matter_id/'matter.json');policy=_json(root/'policy/policy.json')
    if not isinstance(policy,dict) or not policy.get('rules') or not policy.get('authorities'):
        raise PreparationError('Policy metadata is incomplete; analysis cannot proceed.')
    rule_ids=[r['rule_id'] for r in policy['rules']]
    if len(set(rule_ids))!=len(rule_ids):raise PreparationError('Duplicate policy rule identifiers.')
    for rule in policy['rules']:
        if not isinstance(rule['clause_refs'],list) or not isinstance(rule['supported_alternatives'],list):raise PreparationError('Malformed policy rule.')
    manifest=_json(root/'source_manifest.json')['sources']
    sources={s['document_id']:s for s in manifest}
    if len(sources)!=len(manifest): raise PreparationError('Duplicate source identifiers.')
    ids=matter['contract_documents']+matter['document_ids']
    if len(ids)!=len(set(ids)): raise PreparationError('Duplicate matter sources.')
    tracker=matter['tracker']
    if not tracker or len({t['redline_id'] for t in tracker})!=len(tracker) or len({t['clause_ref'] for t in tracker})!=len(tracker):
        raise PreparationError('Missing or ambiguous tracker entries.')
    docs=[];changes=[];warnings=[];discrepancies=[]
    for id in ids:
        if id not in sources: raise PreparationError('Missing required source in manifest.')
        s=sources[id]
        try:
            p=(root/s['path']).resolve(strict=True)
            p.relative_to((root/'sources').resolve())
            if not p.is_file() or p.stat().st_size>20*1024**2: raise ValueError()
            digest=sha256(p.read_bytes()).hexdigest()
            if digest!=s['sha256']: raise ValueError()
        except (OSError,ValueError) as exc: raise PreparationError(f'{id}: missing, changed or unsafe source; refresh the approved source version.') from exc
        if p.suffix=='.pdf':
            pdf=prepare_pdf(p,root/'sources',id);docs.append(Document(id,p.name,digest,authority=s.get('authority','unspecified'),pdf=pdf));warnings.extend(f'{id}: {w}' for w in pdf.warnings)
        elif p.suffix=='.png':
            docs.append(Document(id,p.name,digest,authority=s.get('authority','unspecified'),image=prepare_png(p,root/'sources',id)))
            warnings.append(f'{id}: image prepared, not interpreted or independently text-verified.')
        elif p.suffix=='.docx':
            paragraphs,found=read_docx(p);docs.append(Document(id,p.name,digest,authority=s.get('authority','unspecified'),paragraphs=paragraphs));changes.extend((id,*x) for x in found)
        else: raise PreparationError(f'{id}: unsupported source format.')
    by_clause={}
    for change in changes: by_clause.setdefault(change[2],[]).append(change)
    if any(len(v)!=1 for v in by_clause.values()): raise PreparationError('Duplicate/ambiguous authoritative amendments.')
    if any(t['clause_ref'] not in by_clause for t in tracker): raise PreparationError('Tracker entry lacks an authoritative amendment.')
    units=[];tmap={t['clause_ref']:t for t in tracker}
    for id,paragraph,clause,old,new in changes:
        t=tmap.get(clause);uid=t['redline_id'] if t else f'DOCX:{id}:p{paragraph}:{clause}'
        if t and (t['original_text']!=old or t['proposed_text']!=new): discrepancies.append(f'{uid}: tracker transcription differs; {id}, XML paragraph {paragraph}, controls.')
        if not t: discrepancies.append(f'{uid}: authoritative amendment absent from tracker; included as a supplementary review unit.')
        units.append(Amendment(uid,t['redline_id'] if t else None,clause,old,new,id,paragraph))
    result=PreparedMatter(json.dumps(matter,sort_keys=True),json.dumps(policy,sort_keys=True),tuple(units),tuple(docs),tuple(warnings),tuple(discrepancies))
    check_image_budget(result.images)
    return result


def list_matters(corpus=DEFAULT_CORPUS):
    try:return _list_matters(corpus)
    except PreparationError:raise
    except (KeyError,TypeError,ValueError,AttributeError) as exc:
        raise PreparationError('Matter catalogue metadata is incomplete or malformed.') from exc


def prepare_matter(matter_id: str, corpus=DEFAULT_CORPUS) -> PreparedMatter:
    try:return _prepare_matter(matter_id,corpus)
    except PreparationError:raise
    except (KeyError,TypeError,ValueError,AttributeError) as exc:
        raise PreparationError('Corpus metadata is incomplete or malformed; no complete evidence package is available.') from exc
