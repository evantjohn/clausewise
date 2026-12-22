"""UI-independent contracts. Schema validity is not legal accuracy."""
from __future__ import annotations
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt

Text = Annotated[str, Field(min_length=1)]
Action = Literal['accept', 'counter', 'escalate', 'reject']
Classification = Literal['within_standard', 'within_fallback', 'outside_playbook', 'non_negotiable']
Status = Literal['ready_to_sign', 'negotiate', 'escalate']


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class Citation(Record):
    document_id: Text
    kind: Literal['pdf_text', 'docx_text', 'image_interpretation']
    page: Annotated[StrictInt, Field(gt=0)] | None
    paragraph: Annotated[StrictInt, Field(gt=0)] | None
    quote: str | None
    observation: str | None


class Condition(Record):
    policy_condition: Text
    state: Literal['met', 'unmet', 'unknown']
    explanation: Text
    evidence: tuple[Citation, ...]


class Approval(Record):
    authority: Literal['FINANCE', 'SERVICE_OWNER']
    state: Literal['satisfied', 'pending']
    customer: Text
    scope: Text
    valid_until: str | None
    evidence: tuple[Citation, ...]


class CommercialTerms(Record):
    package: Literal['Standard', 'Premium']
    configuration: Text
    variation: Text


class PriceYear(Record):
    period: Text
    list_price: Text
    discount_percent: Text
    net_charge: Text
    direct_cost: str | None
    evidence: tuple[Citation, ...]


class UnitAssessment(Record):
    unit_id: Text
    classification: Classification
    meaning: Text
    rule_ids: tuple[Text, ...]
    action: Action
    route_id: Text  # STANDARD, REJECT, or a policy-defined alternative
    response_terms: Text
    counter_language: str | None
    commercial_terms: CommercialTerms | None
    price_years: tuple[PriceYear, ...]
    conditions: tuple[Condition, ...]
    approvals: tuple[Approval, ...]
    evidence: tuple[Citation, ...]
    rationale: Text
    limitations: tuple[Text, ...]


class ImageAssessment(Record):
    document_id: Text
    page: Annotated[StrictInt, Field(gt=0)] | None
    readability: Literal['readable', 'partial', 'unreadable']
    observation: Text
    limitations: Text


class DocumentAssessment(Record):
    document_id: Text
    state: Literal['reviewed', 'partial', 'unreadable']
    explanation: Text


class MatterFinding(Record):
    category: Literal['source_discrepancy', 'cross_document', 'approval_scope', 'missing_evidence', 'adversarial_content', 'commercial_dependency']
    explanation: Text
    affected_units: tuple[Text, ...]
    evidence: tuple[Citation, ...]


class ReviewResponse(Record):
    matter_id: Text
    units: tuple[UnitAssessment, ...]
    documents: tuple[DocumentAssessment, ...]
    images: tuple[ImageAssessment, ...]
    findings: tuple[MatterFinding, ...]
    proposed_status: Status
    sales_summary: Annotated[tuple[Text, ...], Field(min_length=3, max_length=5)]


class ReviewState(Record):
    provisional_status: Status
    evidence_completeness: Literal['complete', 'qualified', 'blocked']
    human_review_progress: Literal['not_started', 'in_progress', 'reviewed']
    pending_approvals: tuple[str, ...]
    warnings: tuple[str, ...]
