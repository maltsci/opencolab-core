from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


ExperimentTrackLiteral = Literal["computational", "wetlab"]
ExperimentStatusLiteral = Literal[
    "planned", "running", "completed", "failed", "invalidated"
]


class ExperimentMetricEntry(BaseModel):
    metric_name: str = Field(default="primary_metric", min_length=1, max_length=200)
    sample_id: str | None = Field(default=None, max_length=200)
    condition: str | None = Field(default=None, max_length=500)
    value: float | str | None = None
    unit: str | None = Field(default=None, max_length=100)
    predicted_value: float | str | None = None
    secondary_metric: float | str | None = None
    baseline_value: float | str | None = None
    delta_vs_baseline: str | None = None
    split: str | None = Field(default=None, max_length=100)
    is_primary: bool = True
    is_control: bool = False
    notes: str | None = None


class ExperimentAnomalySchema(BaseModel):
    code: str
    severity: Literal["info", "warning", "high"] = "warning"
    message: str
    metric_name: str | None = None
    sample_id: str | None = None


class ExperimentArtifactSchema(BaseModel):
    asset_id: str
    name: str
    kind: str = "observation"
    sha256: str | None = None


class ExperimentRunCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    track: ExperimentTrackLiteral = "computational"
    status: ExperimentStatusLiteral = "completed"
    round_number: int = Field(default=1, ge=1, le=999)
    ticket_id: str | None = None
    hypothesis_object_id: str | None = None
    protocol_object_id: str | None = None
    baseline_object_id: str | None = None
    parent_run_id: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    metrics: list[ExperimentMetricEntry] = Field(default_factory=list)
    csv_content: str | None = None
    artifacts: list[ExperimentArtifactSchema] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=4000)
    failure_log: str | None = Field(default=None, max_length=20000)


class ExperimentRunUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    status: ExperimentStatusLiteral | None = None
    config: dict[str, Any] | None = None
    metrics: list[ExperimentMetricEntry] | None = None
    notes: str | None = Field(default=None, max_length=4000)
    failure_log: str | None = Field(default=None, max_length=20000)


class ExperimentRunResponse(BaseModel):
    id: str
    short_ref: str
    project_id: str
    ticket_id: str | None = None
    round_number: int
    track: ExperimentTrackLiteral
    title: str
    status: ExperimentStatusLiteral
    hypothesis_object_id: str | None = None
    protocol_object_id: str | None = None
    baseline_object_id: str | None = None
    parent_run_id: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    metrics: list[dict[str, Any]] = Field(default_factory=list)
    anomalies: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None
    failure_log: str | None = None
    created_by: str | None = None
    creator_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ExperimentComparisonRow(BaseModel):
    run_id: str
    short_ref: str
    round_number: int
    track: ExperimentTrackLiteral
    title: str
    status: ExperimentStatusLiteral
    sample_id: str | None = None
    condition: str | None = None
    metric_name: str
    value: float | str | None = None
    unit: str | None = None
    baseline_value: float | str | None = None
    delta_vs_baseline: str | None = None
    provenance_tag: str
    anomalies_count: int = 0


class ExperimentComparisonResponse(BaseModel):
    project_id: str
    baseline_ref: dict[str, Any] | None = None
    run_count: int
    rows: list[ExperimentComparisonRow] = Field(default_factory=list)
    markdown_table: str
    latex_table: str
    anomalies_summary: list[dict[str, Any]] = Field(default_factory=list)
