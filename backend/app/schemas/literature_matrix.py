from typing import Any, Literal

from pydantic import BaseModel, Field


class EvidenceQuoteSchema(BaseModel):
    quote: str
    section_hint: str | None = None
    page_number: int | None = None


class StructuredFieldSchema(BaseModel):
    summary: str | None = None
    status: Literal["extracted", "not_reported"] = "not_reported"
    items: list[str] = Field(default_factory=list)
    quotes: list[EvidenceQuoteSchema] = Field(default_factory=list)


class ExtractedTableSchema(BaseModel):
    title: str | None = None
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    is_ablation: bool = False


class LiteratureMatrixRequest(BaseModel):
    source_ids: list[str] = Field(default_factory=list)
    refresh: bool = False


class LiteratureMatrixRowSchema(BaseModel):
    source_id: str
    asset_id: str | None = None
    asset_revision_id: str | None = None
    title: str
    year: str | None = None
    authors: list[str] = Field(default_factory=list)
    problem: StructuredFieldSchema
    core_method: StructuredFieldSchema
    assumptions: StructuredFieldSchema
    datasets: StructuredFieldSchema
    baselines: StructuredFieldSchema
    key_metrics: StructuredFieldSchema
    ablation_findings: StructuredFieldSchema
    compute_cost: StructuredFieldSchema
    limitations: StructuredFieldSchema
    tables_count: int = 0
    ablation_tables_count: int = 0
    tables: list[ExtractedTableSchema] = Field(default_factory=list)


class LiteratureGapClueSchema(BaseModel):
    kind: Literal["dataset_coverage", "missing_ablation", "missing_compute", "stated_limitation"]
    summary: str
    supporting_source_ids: list[str] = Field(default_factory=list)
    evidence_quotes: list[str] = Field(default_factory=list)


class LiteratureMatrixResponse(BaseModel):
    project_id: str
    row_count: int
    rows: list[LiteratureMatrixRowSchema] = Field(default_factory=list)
    gap_clues: list[LiteratureGapClueSchema] = Field(default_factory=list)
    omitted_source_ids: list[str] = Field(default_factory=list)
    markdown_table: str
    csv_content: str
