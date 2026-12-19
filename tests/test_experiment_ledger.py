"""Tests for Phase 1 Stage 4 Experiment Ledger APIs, anomaly checks, and Stage 5 evidence flow."""

import json
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.models.research_ticket import ResearchTicket
from app.models.source import Chunk, Source
from app.models.user import User
from app.services.experiment_ledger_service import list_verified_runs_for_stage5
from app.services.research_asset_service import materialize_source_asset
from app.services.research_stage_execution import execute_research_stage


async def _create_project_with_source(client, db, user, headers) -> tuple[str, str]:
    resp = await client.post(
        "/api/v1/projects",
        json={"name": f"Ledger Project {uuid.uuid4().hex[:6]}"},
        headers=headers,
    )
    assert resp.status_code == 201
    project_id = resp.json()["id"]

    source = Source(
        type="file",
        name="Baseline Reference Paper",
        owner_id=user.id,
        processing_state="ready",
    )
    db.add(source)
    await db.flush()
    db.add(
        Chunk(
            source_id=source.id,
            chunk_index=0,
            text="The reference baseline accuracy is 81.4% on test_split.",
        )
    )
    await materialize_source_asset(
        db=db,
        source=source,
        owner_id=user.id,
        origin_project_id=project_id,
        origin_session_id=None,
        visibility_scope="project",
        link_type="reference",
    )
    await db.commit()
    return project_id, source.id


@pytest.mark.asyncio
async def test_computational_experiment_run_detects_overfitting_and_compares(
    client, db, researcher_user, researcher_headers
):
    project_id, _ = await _create_project_with_source(
        client, db, researcher_user, researcher_headers
    )

    # Create a second researcher outside the project to verify authorization boundary
    outsider = User(
        id=str(uuid.uuid4()),
        username=f"outsider_{uuid.uuid4().hex[:6]}",
        hashed_password=hash_password("pass1234"),
        role="researcher",
        display_name="Outsider",
    )
    db.add(outsider)
    await db.commit()
    outsider_headers = {"Authorization": f"Bearer {create_access_token(outsider.id)}"}

    create_resp = await client.post(
        f"/api/v1/projects/{project_id}/experiments",
        json={
            "title": "EquiGAT lr=1e-3 ablation",
            "track": "computational",
            "status": "completed",
            "round_number": 1,
            "config": {
                "script_path": "scripts/train_equigat.py",
                "commit_sha": "abc1234",
                "dataset_version": "ogb-molhiv-v2",
                "hyperparameters": "lr=1e-3, epochs=50",
            },
            "metrics": [
                {"metric_name": "roc_auc", "split": "train", "value": 0.98, "unit": "ratio"},
                {"metric_name": "roc_auc", "split": "val", "value": 0.74, "unit": "ratio"},
            ],
            "notes": "Observed sharp train/val divergence after epoch 20.",
        },
        headers=researcher_headers,
    )
    assert create_resp.status_code == 201
    run = create_resp.json()
    assert run["short_ref"].startswith("EXP-R1-")
    assert run["provenance"]["source_type"] == "authenticated_upload"
    assert run["provenance"]["verified"] is True
    anomaly_codes = {a["code"] for a in run["anomalies"]}
    assert "possible_overfitting" in anomaly_codes

    # List & filter
    list_resp = await client.get(
        f"/api/v1/projects/{project_id}/experiments?track=computational",
        headers=researcher_headers,
    )
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Compare & generate grounded Markdown / LaTeX tables
    compare_resp = await client.get(
        f"/api/v1/projects/{project_id}/experiments/compare",
        headers=researcher_headers,
    )
    assert compare_resp.status_code == 200
    comp = compare_resp.json()
    assert comp["run_count"] == 1
    assert f"[{run['short_ref']}]" in comp["markdown_table"]
    assert r"\begin{table}" in comp["latex_table"]
    assert "0.74" in comp["latex_table"]

    # Non-member cannot read or create experiments in this project
    forbidden_resp = await client.get(
        f"/api/v1/projects/{project_id}/experiments",
        headers=outsider_headers,
    )
    assert forbidden_resp.status_code in (403, 404)


@pytest.mark.asyncio
async def test_wetlab_csv_parsing_anomalies_and_strict_empty_rejection(
    client, db, researcher_user, researcher_headers
):
    project_id, _ = await _create_project_with_source(
        client, db, researcher_user, researcher_headers
    )

    # Empty CSV with no metrics rejects with 422 instead of fabricating rows
    bad_csv = await client.post(
        f"/api/v1/projects/{project_id}/experiments",
        json={
            "title": "Invalid empty CSV",
            "track": "wetlab",
            "csv_content": "sample_id,value\n,\n",
        },
        headers=researcher_headers,
    )
    assert bad_csv.status_code == 422

    # Valid CSV without CTRL sample and with high replicate variance flags both anomalies
    csv_text = (
        "sample_id,condition,metric_name,value,unit,notes\n"
        "R1-A,150mM NaCl,MIC,2.0,ug/mL,Batch 1\n"
        "R1-B,150mM NaCl,MIC,12.0,ug/mL,Batch 2 outlier\n"
    )
    ok_resp = await client.post(
        f"/api/v1/projects/{project_id}/experiments",
        json={
            "title": "Round 1 salt tolerance assay",
            "track": "wetlab",
            "round_number": 1,
            "config": {"batch_id": "B-2026-01", "protocol_version": "SOP-1.0"},
            "csv_content": csv_text,
        },
        headers=researcher_headers,
    )
    assert ok_resp.status_code == 201
    data = ok_resp.json()
    codes = {a["code"] for a in data["anomalies"]}
    assert "missing_control" in codes
    assert "high_batch_variance" in codes
    assert len(data["metrics"]) == 2


@pytest.mark.asyncio
async def test_experiment_ledger_flows_into_stage5_empirical_evidence(
    client, db, researcher_user, researcher_headers, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "codex_runtime_enabled", True)
    monkeypatch.setattr(settings, "codex_runtime_workspace_dir", str(tmp_path))
    monkeypatch.setattr(settings, "codex_runtime_sandbox_workspace_dir", "")

    project_id, _ = await _create_project_with_source(
        client, db, researcher_user, researcher_headers
    )

    # Log a real ExperimentRun directly into the Experiment Ledger
    log_resp = await client.post(
        f"/api/v1/projects/{project_id}/experiments",
        json={
            "title": "Verified Round 1 Model Run",
            "track": "computational",
            "status": "completed",
            "round_number": 1,
            "config": {"commit_sha": "deadbeef", "script_path": "run_eval.py"},
            "metrics": [
                {
                    "metric_name": "accuracy",
                    "sample_id": "M1",
                    "condition": "test_split",
                    "value": 91.5,
                    "unit": "%",
                }
            ],
        },
        headers=researcher_headers,
    )
    assert log_resp.status_code == 201
    exp_run = log_resp.json()

    verified_runs = await list_verified_runs_for_stage5(db, project_id=project_id)
    assert len(verified_runs) == 1
    assert verified_runs[0].id == exp_run["id"]

    # Create a Stage 5 manuscript ticket and confirm the ledger run is admitted as empirical_record
    ticket = ResearchTicket(
        project_id=project_id,
        short_key="T-99",
        title="Draft manuscript from ledger",
        stage_category="manuscript_writing",
        created_by=researcher_user.id,
    )
    db.add(ticket)
    await db.commit()

    async def fake_codex(*, cwd: str, **kwargs):
        task_dir = Path(cwd)
        evidence = json.loads((task_dir / "inputs" / "evidence.json").read_text())
        exp_key = f"experiment:{exp_run['id']}"
        assert exp_key in evidence
        assert evidence[exp_key]["kind"] == "empirical_record"
        exp_text = (task_dir / evidence[exp_key]["path"]).read_text()
        assert "91.5" in exp_text
        assert exp_run["short_ref"] in exp_text

        result = {
            "status": "completed",
            "summary": "Drafted grounded manuscript from Experiment Ledger.",
            "selected_skill_ids": [],
            "title": "Grounded Ledger Evaluation",
            "sections": [
                {
                    "heading": "Introduction",
                    "blocks": [
                        {
                            "kind": "proposal",
                            "text": "We investigate improving test accuracy on the project corpus.",
                        }
                    ],
                },
                {
                    "heading": "Methods",
                    "blocks": [
                        {
                            "kind": "proposal",
                            "text": "We evaluate candidate M1 using run_eval.py.",
                        }
                    ],
                },
                {
                    "heading": "Results",
                    "blocks": [
                        {
                            "kind": "claim",
                            "basis": "empirical_record",
                            "text": "Candidate M1 recorded accuracy of 91.5 in test_split.",
                            "citations": [
                                {
                                    "reference_id": exp_key,
                                    "quote": '"value": 91.5',
                                }
                            ],
                        }
                    ],
                },
                {
                    "heading": "Discussion",
                    "blocks": [
                        {
                            "kind": "interpretation",
                            "basis": "empirical_record",
                            "text": "The recorded accuracy of 91.5 is grounded in the Experiment Ledger.",
                            "citations": [
                                {
                                    "reference_id": exp_key,
                                    "quote": '"value": 91.5',
                                }
                            ],
                        }
                    ],
                },
                {
                    "heading": "Limitations",
                    "blocks": [
                        {
                            "kind": "limitation",
                            "text": "Additional replicate runs are needed for variance estimation.",
                        }
                    ],
                },
            ]
        }
        out_dir = task_dir / "outputs"
        out_dir.mkdir(exist_ok=True)
        (out_dir / "result.json").write_text(json.dumps(result))
        return {"status": "completed", "raw_events": []}

    with patch("app.services.research_stage_execution.run_codex_runtime", side_effect=fake_codex):
        execution = await execute_research_stage(
            db,
            ticket=ticket,
            user=researcher_user,
            objects=[],
            phase="manuscript",
        )

    assert execution["status"] == "completed", (
        execution.get("summary"),
        execution.get("validation_reason"),
    )
    assert any(
        item["kind"] == "empirical_record" and item["id"] == f"experiment:{exp_run['id']}"
        for item in execution["manifest"]["evidence"]
    )
    assert "91.5" in execution["manuscript"]
