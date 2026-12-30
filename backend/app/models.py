from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from pydantic import BaseModel, Field

VALID_FIELDS = ("fee", "deadline")
VALID_OPERATIONS = ("SET", "DELETE")


@dataclass(frozen=True)
class CanonicalOffice:
    scholarship_id: str
    official_fee: str
    official_deadline: str
    name: Optional[str] = None
    version: int = 1
    record_id: Optional[int] = None
    change_reason: Optional[str] = "Initial import"


@dataclass(frozen=True)
class CanonicalEdit:
    edit_id: str
    field_name: str
    operation: str  # "SET" or "DELETE"
    new_value: Optional[str]  # normalized string for SET; None for DELETE
    raw_value: Optional[str] = None
    edit_sequence: int = 1


@dataclass(frozen=True)
class CanonicalMessage:
    message_id: str
    scholarship_id: str
    parent_message_id: Optional[str]
    edits: tuple[CanonicalEdit, ...] = ()
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FieldStateRecord:
    effective_value: Optional[str]
    knowledge_status: str  # KNOWN | UNKNOWN | UNDETERMINED
    originating_edit_id: Optional[str]
    last_changing_message_id: Optional[str]


@dataclass(frozen=True)
class EvaluationRecord:
    scholarship_id: str
    message_id: str
    field_name: str
    office_version: Optional[int]
    official_value: Optional[str]
    effective_value: Optional[str]
    knowledge_status: str
    evaluation_status: str  # CORRECT | INCORRECT | UNKNOWN | REQUIRES_REVIEW
    originating_edit_id: Optional[str]
    last_changing_message_id: Optional[str]
    explanation: str


@dataclass(frozen=True)
class GroupRecord:
    group_key: str
    scholarship_id: str
    field_name: str
    originating_edit_id: str
    originating_message_id: str
    status_category: str  # INCORRECT | UNKNOWN
    effective_value: Optional[str]
    official_value: str
    office_version: int
    affected_message_ids: tuple[str, ...]
    note_category: str  # INCORRECT_CORRECTION | UNKNOWN_CLARIFICATION
    note_text: str


@dataclass(frozen=True)
class ReviewCaseRecord:
    scholarship_id: Optional[str]
    case_type: str
    root_message_id: str
    affected_message_ids: tuple[str, ...]
    details: str
    raw_variants: Optional[list[dict[str, Any]]] = None


class ImportJsonRequest(BaseModel):
    office_records: list[dict[str, Any]] = Field(default_factory=list)
    messages: list[dict[str, Any]] = Field(default_factory=list)
    auto_analyze: bool = False


class AnalyzeRequest(BaseModel):
    scholarship_id: Optional[str] = None


class OfficeUpdateRequest(BaseModel):
    scholarship_id: str
    official_fee: Optional[Any] = None
    official_deadline: Optional[Any] = None
    reason: Optional[str] = None
    actor: Optional[str] = "Local Operator"
