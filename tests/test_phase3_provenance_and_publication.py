"""Tests for Phase 3 Provenance Graph, Proposal Canvas context, BibTeX/RIS I/O, and Submission Self-Check."""

import json
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.config import settings
from app.models.research_ticket import ResearchTicket
from app.services.bibliography_io_service import (
    format_bibtex_entry,
    parse_bibtex_entries,
    parse_ris_entries,
)
from app.services.research_stage_execution import execute_research_stage


def test_bibtex_ris_parsers_and_no_fabrication_export():
    bib_text = """
    @inproceedings{smith2025equigat,
      title = {Equivariant Molecular Attention},
      author = {Alice Smith and Bob Lee},
      year = {2025},
      booktitle = {Proceedings of NeurIPS},
      doi = {10.1234/equigat.2025}
    }
    """
    bib_entries = parse_bibtex_entries(bib_text)
    assert len(bib_entries) == 1
    assert bib_entries[0]["title"] == "Equivariant Molecular Attention"
    assert bib_entries[0]["authors"] == ["Alice Smith", "Bob Lee"]
    assert bib_entries[0]["year"] == "2025"
    assert bib_entries[0]["doi"] == "10.1234/equigat.2025"

    ris_text = "\n".join(
        [
            "TY  - JOUR",
            "TI  - Local-First Scientific Copilots",
            "AU  - Chen, Lin",
            "AU  - Zhou, Ming",
            "PY  - 2026/01/15",
            "JO  - Journal of Open Science",
            "DO  - 10.5555/opencolab.2026",
            "ER  -",
        ]
    )
    ris_entries = parse_ris_entries(ris_text)
    assert len(ris_entries) == 1
    assert ris_entries[0]["year"] == "2026"
    assert ris_entries[0]["venue"] == "Journal of Open Science"
    assert len(ris_entries[0]["authors"]) == 2

    # Verified bibliographic metadata emits proper @inproceedings
    verified_bib = format_bibtex_entry(
        ref_id="src-1",
        title="Equivariant Molecular Attention",
        bibliographic=bib_entries[0],
    )
    assert verified_bib.startswith("@inproceedings{refsrc1,")
    assert "author = {Alice Smith and Bob Lee}" in verified_bib
    assert "doi = {10.1234/equigat.2025}" in verified_bib

    # Missing bibliographic metadata MUST fall back strictly to @misc (no fabricated fields)
    unverified_bib = format_bibtex_entry(
        ref_id="src-2",
        title="Unverified Local Note",
        bibliographic=None,
    )
    assert unverified_bib.startswith("@misc{refsrc2,")
    assert "author" not in unverified_bib
    assert "doi" not in unverified_bib


@pytest.mark.asyncio
async def test_phase3_bibliography_import_provenance_canvas_and_submission_check(
    client, db, researcher_user, researcher_headers, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "codex_runtime_enabled", True)
    monkeypatch.setattr(settings, "codex_runtime_workspace_dir", str(tmp_path))
    monkeypatch.setattr(settings, "codex_runtime_sandbox_workspace_dir", "")

    proj_resp = await client.post(
        "/api/v1/projects",
        json={"name": f"Phase3 Project {uuid.uuid4().hex[:6]}"},
        headers=researcher_headers,
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    # 1. Import BibTeX entry into project
    bib_resp = await client.post(
        f"/api/v1/projects/{project_id}/library/import-bibliography",
        json={
            "format": "auto",
            "content": (
                "@article{chen2025,\n"
                "  title = {Verified Benchmark Paper},\n"
                "  author = {Lin Chen and Wei Zhang},\n"
                "  year = {2025},\n"
                "  journal = {Nature Methods},\n"
                "  doi = {10.1038/nmeth.2025},\n"
                "  abstract = {Baseline accuracy reaches 82.5% on benchmark X.}\n"
                "}"
            ),
        },
        headers=researcher_headers,
    )
    assert bib_resp.status_code == 201
    imported = bib_resp.json()
    assert imported["detected_format"] == "bibtex"
    assert imported["imported_count"] == 1
    source_id = imported["entries"][0]["source_id"]

    # 2. Annotate & promote to a Hypothesis Card
    quote = "Baseline accuracy reaches 82.5% on benchmark X."
    ann_resp = await client.post(
        f"/api/v1/sources/{source_id}/annotations",
        json={
            "selected_text": quote,
            "start_offset": 0,
            "end_offset": len(quote),
            "note": "Can surpass 82.5% with equivariant attention",
        },
        headers=researcher_headers,
    )
    assert ann_resp.status_code == 201
    promote_resp = await client.post(
        f"/api/v1/sources/{source_id}/annotations/{ann_resp.json()['id']}/promote",
        json={
            "project_id": project_id,
            "target_type": "hypothesis",
            "title": "Equivariant attention surpasses 82.5% baseline",
        },
        headers=researcher_headers,
    )
    assert promote_resp.status_code == 201
    hyp_obj_id = promote_resp.json()["research_object_id"]

    # 3. Verify Proposal Canvas Context returns promoted card
    ctx_resp = await client.get(
        f"/api/v1/projects/{project_id}/superagent/proposal-context",
        headers=researcher_headers,
    )
    assert ctx_resp.status_code == 200
    assert any(c["id"] == hyp_obj_id for c in ctx_resp.json()["promoted_cards"])

    # 4. Log Experiment Run linked to the Hypothesis Card
    run_resp = await client.post(
        f"/api/v1/projects/{project_id}/experiments",
        json={
            "title": "Round 1 Equivariant Run",
            "track": "computational",
            "status": "completed",
            "round_number": 1,
            "hypothesis_object_id": hyp_obj_id,
            "config": {"commit_sha": "cafebabe", "script_path": "train.py"},
            "metrics": [{"metric_name": "accuracy", "value": 88.4, "unit": "%"}],
        },
        headers=researcher_headers,
    )
    assert run_resp.status_code == 201
    run_id = run_resp.json()["id"]

    # 5. Check bidirectional Provenance Graph for ExperimentRun & Hypothesis Object
    run_prov = await client.get(
        f"/api/v1/projects/{project_id}/provenance/experiment_run/{run_id}",
        headers=researcher_headers,
    )
    assert run_prov.status_code == 200
    assert any(n["entity_id"] == hyp_obj_id for n in run_prov.json()["upstream"])

    hyp_prov = await client.get(
        f"/api/v1/projects/{project_id}/provenance/research_object/{hyp_obj_id}",
        headers=researcher_headers,
    )
    assert hyp_prov.status_code == 200
    assert any(n["entity_id"] == source_id and not n["redacted"] for n in hyp_prov.json()["upstream"])
    assert any(n["entity_id"] == run_id for n in hyp_prov.json()["downstream"])

    # 6. Run Stage 5 Manuscript execution with verified BibTeX + Ledger run, then verify Submission Check
    ticket = ResearchTicket(
        project_id=project_id,
        short_key="T-55",
        title="Stage 5 Verified Manuscript",
        stage_category="manuscript_writing",
        created_by=researcher_user.id,
    )
    db.add(ticket)
    await db.commit()

    async def fake_codex(*, cwd: str, **kwargs):
        task_dir = Path(cwd)
        evidence = json.loads((task_dir / "inputs" / "evidence.json").read_text())
        exp_key = f"experiment:{run_id}"
        assert source_id in evidence
        assert exp_key in evidence
        result = {
            "status": "completed",
            "summary": "Verified manuscript draft generated.",
            "selected_skill_ids": [],
            "title": "Equivariant Benchmark Study",
            "sections": [
                {
                    "heading": "Introduction",
                    "blocks": [
                        {
                            "kind": "claim",
                            "basis": "literature",
                            "text": "Prior work reports baseline accuracy of 82.5 on benchmark X.",
                            "citations": [
                                {
                                    "reference_id": source_id,
                                    "quote": "Baseline accuracy reaches 82.5% on benchmark X.",
                                }
                            ],
                        }
                    ],
                },
                {
                    "heading": "Methods",
                    "blocks": [
                        {
                            "kind": "proposal",
                            "text": "We evaluate an equivariant model via train.py.",
                        }
                    ],
                },
                {
                    "heading": "Results",
                    "blocks": [
                        {
                            "kind": "claim",
                            "basis": "empirical_record",
                            "text": "The recorded run achieved accuracy of 88.4.",
                            "citations": [
                                {
                                    "reference_id": exp_key,
                                    "quote": '"value": 88.4',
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
                            "text": "The recorded 88.4 result improves over the cited literature reference.",
                            "citations": [
                                {
                                    "reference_id": exp_key,
                                    "quote": '"value": 88.4',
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
                            "text": "Single-seed evaluation requires multi-seed replication.",
                        }
                    ],
                },
            ],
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
    assert execution["status"] == "completed", execution.get("validation_reason")
    # Verified imported paper exports as @article with real DOI and authors!
    assert "@article{" in execution["bibtex"]
    assert "Lin Chen and Wei Zhang" in execution["bibtex"]
    assert "10.1038/nmeth.2025" in execution["bibtex"]

    # Persist stage_execution on ticket and call submission-check + ticket provenance APIs
    ticket.deliverable_json = {"stage_execution": execution}
    await db.commit()

    check_resp = await client.get(
        f"/api/v1/projects/{project_id}/tickets/{ticket.id}/submission-check",
        headers=researcher_headers,
    )
    assert check_resp.status_code == 200
    check = check_resp.json()
    assert check["overall_ready"] is True
    item_map = {item["key"]: item["status"] for item in check["items"]}
    assert item_map["claim_evidence_coverage"] == "pass"
    assert item_map["empirical_validation"] == "pass"
    assert item_map["limitation_disclosure"] == "pass"

    # Ticket provenance links back to both the imported source and the experiment run
    tk_prov = await client.get(
        f"/api/v1/projects/{project_id}/provenance/ticket/{ticket.id}",
        headers=researcher_headers,
    )
    assert tk_prov.status_code == 200
    up_ids = {n["entity_id"] for n in tk_prov.json()["upstream"]}
    assert source_id in up_ids
    assert run_id in up_ids
