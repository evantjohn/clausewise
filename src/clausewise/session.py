"""Domain state is independent of temporary Streamlit widget keys."""
from dataclasses import dataclass,replace
from .human_review import ReviewRecord


@dataclass(frozen=True)
class Workspace:
    page: str='home'
    matter_id: str='D-01'
    record: ReviewRecord | None=None
    generation: int=0


def navigate(workspace,page):
    if page not in ('home','workbench'):raise ValueError('Unknown workspace destination.')
    return replace(workspace,page=page)


def select_matter(workspace,matter_id):
    if matter_id==workspace.matter_id:return workspace
    return replace(workspace,matter_id=matter_id,record=None,generation=workspace.generation+1)


def new_analysis(workspace):
    return replace(workspace,record=None,generation=workspace.generation+1)
