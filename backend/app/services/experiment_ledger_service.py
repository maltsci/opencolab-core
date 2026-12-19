"""Evidence-bearing Stage 4 Experiment Ledger service.

Manages structured computational and wet-lab experiment runs, automated anomaly
attribution, real Stage 2 baseline resolution, cross-run comparison, and
provenance-tagged Markdown/LaTeX table generation for Stage 5 manuscripts.
"""

from __future__ import annotations

import csv
import io
import math
import statistics
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.experiment_run import ExperimentRun
from app.models.research_asset import ProjectAssetLink, ResearchAsset
from app.models.research_object import ResearchObject
from app.models.research_ticket import ResearchTicket
from app.models.user import User
from app.schemas.experiment_ledger import (
    ExperimentComparisonResponse,
    ExperimentComparisonRow,
    ExperimentRunCreateRequest,
    ExperimentRunResponse,
    ExperimentRunUpdateRequest,
)
from app.services.activity_service import log_activity

VERIFIED_PROVENANCE_SOURCES = frozenset({"authenticated_upload", "codex_execution"})


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(float(val)) else None
    text = str(val).strip()
    if not text:
        return None
    try:
        parsed = float(text)
        return parsed if math.isfinite(parsed) else None
    except ValueError:
        return None


def build_short_ref(run: ExperimentRun) -> str:
    return f"EXP-R{run.round_number}-{run.id[:6].upper()}"


def _escape_md(text: Any) -> str:
    return str(text if text is not None else "-").replace("|", "\\|").replace("\n", " ").strip() or "-"


def _escape_latex(text: Any) -> str:
    raw = str(text if text is not None else "-").replace("\n", " ").strip() or "-"
    replacements = (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    )
    for src, dst in replacements:
        raw = raw.replace(src, dst)
    return raw


def parse_metrics_from_csv(csv_content: str) -> list[dict[str, Any]]:
    """Parse structured experiment measurements from CSV text.

    Raises ValueError if CSV has no valid data rows; never fabricates rows.
    """
    cleaned = (csv_content or "").strip()
    if not cleaned:
        raise ValueError("CSV content is empty")
    reader = csv.DictReader(io.StringIO(cleaned))
    rows: list[dict[str, Any]] = []
    for raw in reader:
        if not raw:
            continue
        norm = {
            (k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
            for k, v in raw.items()
            if k is not None
        }
        sample_id = norm.get("sample_id") or norm.get("sample") or norm.get("id") or None
        raw_val = (
            norm.get("value")
            if norm.get("value") not in (None, "")
            else norm.get("measured_value")
        )
        condition = norm.get("condition") or norm.get("variant") or None
        metric_name = norm.get("metric_name") or norm.get("metric") or "measured_value"
        if sample_id is None and raw_val in (None, "") and condition is None:
            continue
        num_val = _to_float(raw_val)
        pred_raw = norm.get("predicted_value")
        pred_val = _to_float(pred_raw)
        sec_raw = norm.get("secondary_metric")
        sec_val = _to_float(sec_raw)
        is_ctrl = bool(
            (sample_id and sample_id.upper().startswith("CTRL"))
            or norm.get("is_control") in ("true", "1", "yes")
        )
        rows.append(
            {
                "metric_name": metric_name,
                "sample_id": sample_id,
                "condition": condition,
                "value": num_val if num_val is not None else raw_val,
                "unit": norm.get("unit") or None,
                "predicted_value": pred_val if pred_val is not None else (pred_raw or None),
                "secondary_metric": sec_val if sec_val is not None else (sec_raw or None),
                "split": norm.get("split") or None,
                "is_primary": norm.get("is_primary") not in ("false", "0", "no"),
                "is_control": is_ctrl,
                "notes": norm.get("notes") or None,
            }
        )
    if not rows:
        raise ValueError("No valid experiment measurement rows found in CSV content")
    return rows


async def resolve_project_baseline_reference(
    db: AsyncSession,
    project_id: str,
) -> dict[str, Any] | None:
    """Resolve the latest approved Stage 2 baseline metric for a project.

    Returns None if no numeric baseline exists (never falls back to hardcoded numbers).
    """
    result = await db.execute(
        select(ResearchObject)
        .join(ResearchAsset, ResearchAsset.research_object_id == ResearchObject.id)
        .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
        .where(
            ProjectAssetLink.project_id == project_id,
            ResearchAsset.deleted_at.is_(None),
            ResearchAsset.publication_status == "active",
            ResearchObject.type == "baseline_scheme",
        )
        .order_by(ResearchObject.created_at.desc())
    )
    baselines = list(result.scalars().all())
    for obj in baselines:
        data = obj.content_json or {}
        execution = data.get("execution") or {}
        exec_metrics = execution.get("metrics") or []
        if isinstance(exec_metrics, list):
            for metric in exec_metrics:
                if not isinstance(metric, dict):
                    continue
                val = _to_float(metric.get("observed_value"))
                if val is None:
                    val = _to_float(metric.get("reported_value"))
                if val is not None:
                    return {
                        "baseline_object_id": obj.id,
                        "short_ref": f"BL-{obj.id[:6].upper()}",
                        "title": obj.title or "Approved Baseline",
                        "metric_name": metric.get("name") or "baseline_metric",
                        "value": val,
                        "unit": metric.get("unit"),
                        "execution_id": execution.get("execution_id"),
                    }
        claimed = _to_float(data.get("baseline_value"))
        if claimed is not None:
            return {
                "baseline_object_id": obj.id,
                "short_ref": f"BL-{obj.id[:6].upper()}",
                "title": obj.title or "Approved Baseline",
                "metric_name": data.get("metric_name") or "baseline_metric",
                "value": claimed,
                "unit": data.get("unit"),
                "execution_id": None,
            }
    return None


async def resolve_latest_project_object_id(
    db: AsyncSession,
    project_id: str,
    object_type: str,
) -> str | None:
    result = await db.execute(
        select(ResearchObject.id)
        .join(ResearchAsset, ResearchAsset.research_object_id == ResearchObject.id)
        .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
        .where(
            ProjectAssetLink.project_id == project_id,
            ResearchAsset.deleted_at.is_(None),
            ResearchAsset.publication_status == "active",
            ResearchObject.type == object_type,
        )
        .order_by(ResearchObject.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


def enrich_metrics_with_baseline(
    metrics: list[dict[str, Any]],
    baseline_ref: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Compute baseline delta fields cleanly without fabricating a baseline."""
    enriched: list[dict[str, Any]] = []
    ref_val = _to_float(baseline_ref.get("value")) if baseline_ref else None
    for row in metrics:
        item = dict(row)
        sample_id = str(item.get("sample_id") or "")
        if sample_id.upper().startswith("CTRL"):
            item["is_control"] = True
        row_baseline = _to_float(item.get("baseline_value"))
        effective_bl = row_baseline if row_baseline is not None else ref_val
        if effective_bl is not None and item.get("baseline_value") is None:
            item["baseline_value"] = effective_bl
        val_num = _to_float(item.get("value"))
        if val_num is not None and effective_bl is not None and effective_bl != 0:
            diff = val_num - effective_bl
            pct = (diff / abs(effective_bl)) * 100.0
            sign = "+" if diff >= 0 else ""
            item["delta_vs_baseline"] = f"{sign}{round(diff, 4)} ({sign}{round(pct, 1)}%)"
        elif not item.get("delta_vs_baseline"):
            item["delta_vs_baseline"] = None
        enriched.append(item)
    return enriched


def detect_experiment_anomalies(
    *,
    track: str,
    status: str,
    metrics: list[dict[str, Any]],
    config: dict[str, Any],
    failure_log: str | None = None,
) -> list[dict[str, Any]]:
    """Run deterministic scientific quality and anomaly checks on an experiment run."""
    anomalies: list[dict[str, Any]] = []

    if status == "failed":
        anomalies.append(
            {
                "code": "run_failed",
                "severity": "high",
                "message": "Experiment run failed; inspect failure log before drawing conclusions.",
                "metric_name": None,
                "sample_id": None,
            }
        )
        return anomalies

    numeric_rows: list[tuple[dict[str, Any], float]] = []
    non_control_numeric: list[tuple[dict[str, Any], float]] = []
    has_control = False
    for row in metrics:
        sample_id = str(row.get("sample_id") or "")
        is_ctrl = bool(row.get("is_control")) or sample_id.upper().startswith("CTRL")
        if is_ctrl:
            has_control = True
        val_num = _to_float(row.get("value"))
        if val_num is not None:
            numeric_rows.append((row, val_num))
            if not is_ctrl:
                non_control_numeric.append((row, val_num))

    if status == "completed" and not numeric_rows:
        anomalies.append(
            {
                "code": "missing_numeric_observations",
                "severity": "warning",
                "message": "Completed run has no numeric observations; quantitative comparison is unavailable.",
                "metric_name": None,
                "sample_id": None,
            }
        )
        return anomalies

    if track == "wetlab" and non_control_numeric and not has_control:
        anomalies.append(
            {
                "code": "missing_control",
                "severity": "warning",
                "message": "No baseline/control sample (e.g. CTRL-*) recorded in this wet-lab batch.",
                "metric_name": None,
                "sample_id": None,
            }
        )

    if status == "completed" and len(non_control_numeric) == 1:
        anomalies.append(
            {
                "code": "small_sample_warning",
                "severity": "info",
                "message": "Only a single non-control observation is recorded; replicate runs are recommended for statistical confidence.",
                "metric_name": non_control_numeric[0][0].get("metric_name"),
                "sample_id": non_control_numeric[0][0].get("sample_id"),
            }
        )

    # Check train vs val/test gap for possible overfitting on computational runs
    if track == "computational":
        train_vals: dict[str, float] = {}
        eval_vals: dict[str, float] = {}
        for row, val_num in numeric_rows:
            split = str(row.get("split") or "").strip().lower()
            mname = str(row.get("metric_name") or "").strip().lower()
            if split == "train" or mname.startswith("train_"):
                base_name = mname.removeprefix("train_") or "metric"
                train_vals[base_name] = val_num
            elif split in {"val", "validation", "test"} or mname.startswith(("val_", "test_")):
                base_name = mname.removeprefix("val_").removeprefix("test_") or "metric"
                eval_vals[base_name] = val_num
        for base_name, tr_val in train_vals.items():
            if base_name in eval_vals:
                ev_val = eval_vals[base_name]
                denom = max(abs(tr_val), 1e-9)
                rel_gap = abs(tr_val - ev_val) / denom
                if rel_gap > 0.15 and abs(tr_val - ev_val) > 0.05:
                    anomalies.append(
                        {
                            "code": "possible_overfitting",
                            "severity": "high",
                            "message": (
                                f"Large train/eval divergence on '{base_name}' "
                                f"(train={tr_val}, eval={ev_val}, gap={round(rel_gap * 100, 1)}%); "
                                "check for overfitting or data split mismatch."
                            ),
                            "metric_name": base_name,
                            "sample_id": None,
                        }
                    )

    # Check high variance across replicates in the same (metric_name, condition)
    grouped: dict[tuple[str, str], list[float]] = {}
    for row, val_num in non_control_numeric:
        key = (
            str(row.get("metric_name") or "metric"),
            str(row.get("condition") or "default"),
        )
        grouped.setdefault(key, []).append(val_num)
    for (mname, cond), vals in grouped.items():
        if len(vals) >= 2:
            mean_val = statistics.fmean(vals)
            if abs(mean_val) > 1e-9:
                stdev = statistics.stdev(vals)
                cv = stdev / abs(mean_val)
                if cv > 0.30:
                    anomalies.append(
                        {
                            "code": "high_batch_variance",
                            "severity": "warning",
                            "message": (
                                f"High replicate variance (CV={round(cv * 100, 1)}%) for "
                                f"'{mname}' under '{cond}'; inspect possible batch effect."
                            ),
                            "metric_name": mname,
                            "sample_id": None,
                        }
                    )

    # Check strong divergence between predicted and measured values
    for row, val_num in non_control_numeric:
        pred_num = _to_float(row.get("predicted_value"))
        if pred_num is not None and abs(pred_num) > 1e-9:
            rel_diff = abs(val_num - pred_num) / abs(pred_num)
            if rel_diff > 0.50:
                anomalies.append(
                    {
                        "code": "prediction_divergence",
                        "severity": "info",
                        "message": (
                            f"Observed value ({val_num}) diverges by {round(rel_diff * 100, 1)}% "
                            f"from predicted value ({pred_num}) for {row.get('sample_id') or row.get('metric_name')}."
                        ),
                        "metric_name": row.get("metric_name"),
                        "sample_id": row.get("sample_id"),
                    }
                )

    if track == "computational" and not config.get("commit_sha") and not config.get("script_path"):
        anomalies.append(
            {
                "code": "missing_reproducibility_ref",
                "severity": "info",
                "message": "Computational run has no commit SHA or script path recorded; attach code provenance for full reproducibility.",
                "metric_name": None,
                "sample_id": None,
            }
        )

    if failure_log and status == "completed":
        anomalies.append(
            {
                "code": "warnings_in_log",
                "severity": "info",
                "message": "Run completed with non-empty diagnostic log attached.",
                "metric_name": None,
                "sample_id": None,
            }
        )

    return anomalies


async def _validate_optional_project_refs(
    db: AsyncSession,
    *,
    project_id: str,
    ticket_id: str | None,
    parent_run_id: str | None,
) -> None:
    if ticket_id:
        ticket = await db.scalar(
            select(ResearchTicket).where(
                ResearchTicket.id == ticket_id,
                ResearchTicket.project_id == project_id,
            )
        )
        if ticket is None:
            raise HTTPException(
                status_code=404,
                detail="Referenced research ticket not found in this project",
            )
    if parent_run_id:
        parent = await db.scalar(
            select(ExperimentRun).where(
                ExperimentRun.id == parent_run_id,
                ExperimentRun.project_id == project_id,
            )
        )
        if parent is None:
            raise HTTPException(
                status_code=404,
                detail="Referenced parent experiment run not found in this project",
            )


async def create_experiment_run(
    db: AsyncSession,
    *,
    project_id: str,
    user: User,
    body: ExperimentRunCreateRequest,
    source_type: str = "authenticated_upload",
    execution_id: str | None = None,
    input_manifest_hash: str | None = None,
) -> ExperimentRun:
    await _validate_optional_project_refs(
        db,
        project_id=project_id,
        ticket_id=body.ticket_id,
        parent_run_id=body.parent_run_id,
    )

    raw_metrics: list[dict[str, Any]] = [m.model_dump() for m in body.metrics]
    if body.csv_content and body.csv_content.strip():
        try:
            csv_rows = parse_metrics_from_csv(body.csv_content)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        raw_metrics.extend(csv_rows)

    baseline_ref = await resolve_project_baseline_reference(db, project_id)
    baseline_object_id = body.baseline_object_id or (
        baseline_ref["baseline_object_id"] if baseline_ref else None
    )
    protocol_object_id = body.protocol_object_id or (
        await resolve_latest_project_object_id(db, project_id, "experiment_protocol")
    )

    enriched_metrics = enrich_metrics_with_baseline(raw_metrics, baseline_ref)
    anomalies = detect_experiment_anomalies(
        track=body.track,
        status=body.status,
        metrics=enriched_metrics,
        config=body.config,
        failure_log=body.failure_log,
    )

    provenance = {
        "source_type": source_type,
        "submitted_by": user.id,
        "submitted_by_name": user.display_name or user.username,
        "submitted_at": _now_iso(),
        "execution_id": execution_id,
        "input_manifest_hash": input_manifest_hash,
        "verified": source_type in VERIFIED_PROVENANCE_SOURCES,
    }

    run = ExperimentRun(
        project_id=project_id,
        ticket_id=body.ticket_id,
        round_number=body.round_number,
        track=body.track,
        title=body.title.strip(),
        status=body.status,
        hypothesis_object_id=body.hypothesis_object_id,
        protocol_object_id=protocol_object_id,
        baseline_object_id=baseline_object_id,
        parent_run_id=body.parent_run_id,
        config_json=body.config,
        metrics_json=enriched_metrics,
        anomalies_json=anomalies,
        artifacts_json=[a.model_dump() for a in body.artifacts],
        provenance_json=provenance,
        notes=body.notes,
        failure_log=body.failure_log,
        created_by=user.id,
    )
    db.add(run)
    await db.flush()
    await log_activity(
        db,
        project_id=project_id,
        actor_id=user.id,
        action="experiment_run_logged",
        target_type="experiment_run",
        target_id=run.id,
        target_title=f"{build_short_ref(run)}: {run.title}",
    )
    await db.refresh(run, attribute_names=["creator"])
    return run


async def record_experiment_run_from_wetlab(
    db: AsyncSession,
    *,
    ticket: ResearchTicket,
    user: User,
    measurements: list[dict[str, Any]],
    experiment_note: str | None = None,
    config: dict[str, Any] | None = None,
) -> ExperimentRun:
    """Create a persisted ExperimentRun when authenticated wet-lab observations are uploaded."""
    round_num = ticket.iteration_round or 1
    metrics_payload: list[dict[str, Any]] = []
    for row in measurements:
        sample_id = str(row.get("sample_id") or "").strip() or None
        is_ctrl = bool(sample_id and sample_id.upper().startswith("CTRL"))
        val = _to_float(row.get("measured_value"))
        if val is None:
            val = _to_float(row.get("value"))
        raw_val = val if val is not None else row.get("measured_value")
        metrics_payload.append(
            {
                "metric_name": str(row.get("metric_name") or "measured_value"),
                "sample_id": sample_id,
                "condition": row.get("condition") or f"Round {round_num}",
                "value": raw_val,
                "unit": row.get("unit"),
                "predicted_value": row.get("predicted_value"),
                "secondary_metric": row.get("secondary_metric"),
                "is_primary": True,
                "is_control": is_ctrl,
                "notes": row.get("notes"),
            }
        )

    baseline_ref = await resolve_project_baseline_reference(db, ticket.project_id)
    protocol_object_id = await resolve_latest_project_object_id(
        db, ticket.project_id, "experiment_protocol"
    )
    enriched_metrics = enrich_metrics_with_baseline(metrics_payload, baseline_ref)
    anomalies = detect_experiment_anomalies(
        track="wetlab",
        status="completed",
        metrics=enriched_metrics,
        config=config or {},
        failure_log=None,
    )
    run = ExperimentRun(
        project_id=ticket.project_id,
        ticket_id=ticket.id,
        round_number=round_num,
        track="wetlab",
        title=f"Round {round_num} Empirical Observations ({ticket.short_key})",
        status="completed",
        protocol_object_id=protocol_object_id,
        baseline_object_id=baseline_ref["baseline_object_id"] if baseline_ref else None,
        config_json=config or {"ticket_short_key": ticket.short_key},
        metrics_json=enriched_metrics,
        anomalies_json=anomalies,
        artifacts_json=[],
        provenance_json={
            "source_type": "authenticated_upload",
            "submitted_by": user.id,
            "submitted_by_name": user.display_name or user.username,
            "submitted_at": _now_iso(),
            "ticket_id": ticket.id,
            "verified": True,
        },
        notes=experiment_note,
        created_by=user.id,
    )
    db.add(run)
    await db.flush()
    return run


async def update_experiment_run(
    db: AsyncSession,
    *,
    run: ExperimentRun,
    user: User,
    body: ExperimentRunUpdateRequest,
) -> ExperimentRun:
    if body.title is not None:
        run.title = body.title.strip()
    if body.status is not None:
        run.status = body.status
    if body.config is not None:
        run.config_json = body.config
    if body.notes is not None:
        run.notes = body.notes
    if body.failure_log is not None:
        run.failure_log = body.failure_log
    if body.metrics is not None:
        baseline_ref = await resolve_project_baseline_reference(db, run.project_id)
        run.metrics_json = enrich_metrics_with_baseline(
            [m.model_dump() for m in body.metrics], baseline_ref
        )

    run.anomalies_json = detect_experiment_anomalies(
        track=run.track,
        status=run.status,
        metrics=list(run.metrics_json or []),
        config=dict(run.config_json or {}),
        failure_log=run.failure_log,
    )
    run.provenance_json = {
        **(run.provenance_json or {}),
        "updated_by": user.id,
        "updated_at": _now_iso(),
    }
    await db.flush()
    await db.refresh(run, attribute_names=["creator"])
    return run


async def list_experiment_runs(
    db: AsyncSession,
    *,
    project_id: str,
    track: str | None = None,
    status_filter: str | None = None,
    ticket_id: str | None = None,
    round_number: int | None = None,
) -> list[ExperimentRun]:
    stmt = (
        select(ExperimentRun)
        .options(selectinload(ExperimentRun.creator))
        .where(ExperimentRun.project_id == project_id)
    )
    if track:
        stmt = stmt.where(ExperimentRun.track == track)
    if status_filter:
        stmt = stmt.where(ExperimentRun.status == status_filter)
    if ticket_id:
        stmt = stmt.where(ExperimentRun.ticket_id == ticket_id)
    if round_number is not None:
        stmt = stmt.where(ExperimentRun.round_number == round_number)
    stmt = stmt.order_by(ExperimentRun.round_number.desc(), ExperimentRun.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


def serialize_run_response(run: ExperimentRun) -> ExperimentRunResponse:
    creator_name = None
    if run.creator is not None:
        creator_name = run.creator.display_name or run.creator.username
    elif isinstance(run.provenance_json, dict):
        creator_name = run.provenance_json.get("submitted_by_name")
    return ExperimentRunResponse(
        id=run.id,
        short_ref=build_short_ref(run),
        project_id=run.project_id,
        ticket_id=run.ticket_id,
        round_number=run.round_number,
        track=run.track,  # type: ignore[arg-type]
        title=run.title,
        status=run.status,  # type: ignore[arg-type]
        hypothesis_object_id=run.hypothesis_object_id,
        protocol_object_id=run.protocol_object_id,
        baseline_object_id=run.baseline_object_id,
        parent_run_id=run.parent_run_id,
        config=dict(run.config_json or {}),
        metrics=list(run.metrics_json or []),
        anomalies=list(run.anomalies_json or []),
        artifacts=list(run.artifacts_json or []),
        provenance=dict(run.provenance_json or {}),
        notes=run.notes,
        failure_log=run.failure_log,
        created_by=run.created_by,
        creator_name=creator_name,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def build_grounded_tables(
    rows: list[ExperimentComparisonRow],
    baseline_ref: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Generate publication-ready Markdown and LaTeX tables with provenance anchors."""
    if not rows:
        empty_md = "_No recorded experiment observations available for comparison._"
        empty_tex = "% No recorded experiment observations available for comparison."
        return empty_md, empty_tex

    md_lines = [
        "| Provenance | Round | Track | Sample / Condition | Metric | Value | Baseline | Delta |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    tex_lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\caption{Grounded Experiment Comparison (auto-generated from Experiment Ledger)}",
        r"\begin{tabular}{llclllll}",
        r"\toprule",
        r"Provenance & Round & Track & Sample / Condition & Metric & Value & Baseline & Delta \\",
        r"\midrule",
    ]
    if baseline_ref:
        bl_val = baseline_ref.get("value")
        bl_unit = f" {baseline_ref['unit']}" if baseline_ref.get("unit") else ""
        bl_tag = f"[{baseline_ref['short_ref']}]"
        md_lines.append(
            f"| `{bl_tag}` | BL | baseline | {_escape_md(baseline_ref.get('title'))} "
            f"| {_escape_md(baseline_ref.get('metric_name'))} | {_escape_md(f'{bl_val}{bl_unit}')} | - | Reference |"
        )
        tex_lines.append(
            f"{_escape_latex(bl_tag)} & BL & baseline & {_escape_latex(baseline_ref.get('title'))} "
            f"& {_escape_latex(baseline_ref.get('metric_name'))} & {_escape_latex(f'{bl_val}{bl_unit}')} & -- & Reference \\\\"
        )

    for row in rows:
        label = " / ".join(p for p in (row.sample_id, row.condition) if p) or row.title
        val_display = f"{row.value} {row.unit}".strip() if row.unit and row.value is not None else row.value
        md_lines.append(
            f"| `{row.provenance_tag}` | R{row.round_number} | {row.track} | {_escape_md(label)} "
            f"| {_escape_md(row.metric_name)} | {_escape_md(val_display)} "
            f"| {_escape_md(row.baseline_value)} | {_escape_md(row.delta_vs_baseline)} |"
        )
        tex_lines.append(
            f"{_escape_latex(row.provenance_tag)} & R{row.round_number} & {_escape_latex(row.track)} "
            f"& {_escape_latex(label)} & {_escape_latex(row.metric_name)} "
            f"& {_escape_latex(val_display)} & {_escape_latex(row.baseline_value)} "
            f"& {_escape_latex(row.delta_vs_baseline)} \\\\"
        )

    tex_lines.extend(
        [
            r"\bottomrule",
            r"\end{tabular}",
            r"\label{tab:experiment_ledger_comparison}",
            r"\end{table}",
        ]
    )
    return "\n".join(md_lines), "\n".join(tex_lines)


async def compare_experiment_runs(
    db: AsyncSession,
    *,
    project_id: str,
    run_ids: list[str] | None = None,
) -> ExperimentComparisonResponse:
    stmt = (
        select(ExperimentRun)
        .options(selectinload(ExperimentRun.creator))
        .where(ExperimentRun.project_id == project_id)
    )
    if run_ids:
        stmt = stmt.where(ExperimentRun.id.in_(run_ids))
    else:
        stmt = stmt.where(ExperimentRun.status == "completed")
    stmt = stmt.order_by(ExperimentRun.round_number.asc(), ExperimentRun.created_at.asc())
    runs = list((await db.execute(stmt)).scalars().all())
    baseline_ref = await resolve_project_baseline_reference(db, project_id)

    rows: list[ExperimentComparisonRow] = []
    anomalies_summary: list[dict[str, Any]] = []
    for run in runs:
        short_ref = build_short_ref(run)
        provenance_tag = f"[{short_ref}]"
        run_anomalies = list(run.anomalies_json or [])
        for anomaly in run_anomalies:
            anomalies_summary.append({"run_id": run.id, "short_ref": short_ref, **anomaly})

        metrics = list(run.metrics_json or [])
        if not metrics:
            rows.append(
                ExperimentComparisonRow(
                    run_id=run.id,
                    short_ref=short_ref,
                    round_number=run.round_number,
                    track=run.track,  # type: ignore[arg-type]
                    title=run.title,
                    status=run.status,  # type: ignore[arg-type]
                    metric_name="-",
                    value=None,
                    provenance_tag=provenance_tag,
                    anomalies_count=len(run_anomalies),
                )
            )
            continue

        for m in metrics:
            rows.append(
                ExperimentComparisonRow(
                    run_id=run.id,
                    short_ref=short_ref,
                    round_number=run.round_number,
                    track=run.track,  # type: ignore[arg-type]
                    title=run.title,
                    status=run.status,  # type: ignore[arg-type]
                    sample_id=m.get("sample_id"),
                    condition=m.get("condition"),
                    metric_name=str(m.get("metric_name") or "measured_value"),
                    value=m.get("value"),
                    unit=m.get("unit"),
                    baseline_value=m.get("baseline_value"),
                    delta_vs_baseline=m.get("delta_vs_baseline"),
                    provenance_tag=provenance_tag,
                    anomalies_count=len(run_anomalies),
                )
            )

    markdown_table, latex_table = build_grounded_tables(rows, baseline_ref)
    return ExperimentComparisonResponse(
        project_id=project_id,
        baseline_ref=baseline_ref,
        run_count=len(runs),
        rows=rows,
        markdown_table=markdown_table,
        latex_table=latex_table,
        anomalies_summary=anomalies_summary,
    )


async def list_verified_runs_for_stage5(
    db: AsyncSession,
    *,
    project_id: str,
) -> list[ExperimentRun]:
    """Return completed ExperimentRuns with verified upload or sandbox provenance."""
    runs = await list_experiment_runs(db, project_id=project_id, status_filter="completed")
    verified: list[ExperimentRun] = []
    for run in runs:
        prov = run.provenance_json or {}
        source_type = prov.get("source_type")
        if source_type in VERIFIED_PROVENANCE_SOURCES and (run.metrics_json or []):
            verified.append(run)
    return verified
