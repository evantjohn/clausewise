"""Credential-free response adapter. No evaluator imports or model calls."""
import json
from pathlib import Path
from .engine import accept_response,ReviewFailure

DEMO_ROOT=Path(__file__).resolve().parents[2]/'demo/curated'


def profiles(matter_id):
    index=json.loads((DEMO_ROOT/'index.json').read_text())
    return tuple(r['profile'] for r in index['responses'] if r['matter_id']==matter_id)


def run_demo(prepared,profile=None):
    choices=profiles(prepared.matter['matter_id'])
    if not choices: raise ReviewFailure('No curated demonstration is available for this matter.')
    profile=profile or choices[0]
    if profile not in choices: raise ReviewFailure('Unknown curated negotiating route.')
    path=DEMO_ROOT/f"{prepared.matter['matter_id']}--{profile}.json"
    try:raw=json.loads(path.read_text())
    except (OSError,ValueError):raise ReviewFailure('The curated response cannot be read.') from None
    return accept_response(prepared,raw,origin='curated_demo',model='authored-demo-v1')
