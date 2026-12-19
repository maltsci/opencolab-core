from typing import Any, Literal

from pydantic import BaseModel, Field


ProvenanceEntityType = Literal["source", "research_object", "experiment_run", "ticket"]


class ProvenanceNodeSchema(BaseModel):
    entity_type: ProvenanceEntityType
    entity_id: str
    title: str
    relation: str
    subtitle: str | None = None
    asset_id: str | None = None
    quote: str | None = None
    jump_url: str | None = None
    redacted: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProvenanceResponse(BaseModel):
    project_id: str
    entity_type: ProvenanceEntityType
    entity_id: str
    title: str
    upstream: list[ProvenanceNodeSchema] = Field(default_factory=list)
    downstream: list[ProvenanceNodeSchema] = Field(default_factory=list)


class BibliographyImportRequest(BaseModel):
    format: Literal["auto", "bibtex", "ris"] = "auto"
    content: str = Field(min_length=1, max_length=200000)


class ImportedBibEntrySchema(BaseModel):
    source_id: str
    asset_id: str
    title: str
    year: str | None = None
    authors: list[str] = Field(default_factory=list)
    doi: str | None = None
    venue: str | None = None


class BibliographyImportResponse(BaseModel):
    project_id: str
    detected_format: Literal["bibtex", "ris"]
    imported_count: int
    entries: list[ImportedBibEntrySchema] = Field(default_factory=list)


class ProposalCanvasContextResponse(BaseModel):
    project_id: str
    research_directions: list[dict[str, Any]] = Field(default_factory=list)
    lab_resources: list[dict[str, Any]] = Field(default_factory=list)
    promoted_cards: list[dict[str, Any]] = Field(default_factory=list)


class SubmissionCheckItemSchema(BaseModel):
    key: str
    title: str
    status: Literal["pass", "warning", "fail"]
    detail: str
    affected_sections: list[str] = Field(default_factory=list)


class SubmissionSelfCheckResponse(BaseModel):
    ticket_id: str
    project_id: str
    overall_ready: bool
    pass_count: int
    warning_count: int
    fail_count: int
    items: list[SubmissionCheckItemSchema] = Field(default_factory=list)
