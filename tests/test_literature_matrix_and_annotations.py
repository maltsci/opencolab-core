"""Tests for Phase 2 Literature Matrix extraction, gap clues, and annotation promotion."""

import uuid

import pytest
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.models.research_object import ResearchObject
from app.models.source import Chunk, Source
from app.models.trace import SourceExtraction
from app.models.user import User
from app.services.literature_matrix_service import extract_paper_structured_card
from app.services.research_asset_service import materialize_source_asset


def test_structured_card_extracts_tables_ablations_and_abstains_honestly():
    markdown = """# EquiGAT: Equivariant Molecular Graphs

## Introduction
Existing GNNs struggle with geometric symmetries on molecular graphs, creating a major bottleneck for property prediction.

## Method
We propose EquiGAT, an equivariant attention framework evaluated on OGB-MolHIV and QM9 compared against SchNet and GIN.
We assume fixed 3D conformers are provided during training.

## Experiments
EquiGAT achieves ROC-AUC of 84.2% on OGB-MolHIV using 4 A100 GPUs and 12M parameters.

### Main Results
| Model | OGB-MolHIV | QM9 |
| --- | --- | --- |
| GIN | 75.5% | 0.042 |
| EquiGAT | 84.2% | 0.021 |

### Ablation Study
| Variant | ROC-AUC |
| --- | --- |
| Full EquiGAT | 84.2% |
| w/o Equivariant Gate | 79.1% |

## Limitations
Our method is limited to small organic molecules and fails when conformer coordinates are noisy.
"""
    card = extract_paper_structured_card(
        source_id="src-1",
        title="EquiGAT",
        text=markdown,
    )
    assert card.problem.status == "extracted"
    assert card.core_method.status == "extracted"
    assert card.assumptions.status == "extracted"
    assert "OGB-MolHIV" in card.datasets.items
    assert "QM9" in card.datasets.items
    assert card.baselines.status == "extracted"
    assert card.key_metrics.status == "extracted"
    assert card.ablation_findings.status == "extracted"
    assert card.compute_cost.status == "extracted"
    assert card.limitations.status == "extracted"
    assert card.tables_count == 2
    assert card.ablation_tables_count == 1
    assert any("84.2%" in q.quote for q in card.key_metrics.quotes)

    # Sparse note with no tables/compute/limitations must abstain cleanly
    sparse = extract_paper_structured_card(
        source_id="src-2",
        title="Short Note",
        text="This short memo outlines a preliminary workflow idea for local lab indexing.",
    )
    assert sparse.datasets.status == "not_reported"
    assert sparse.ablation_findings.status == "not_reported"
    assert sparse.compute_cost.status == "not_reported"
    assert sparse.limitations.status == "not_reported"


@pytest.mark.asyncio
async def test_literature_matrix_api_gap_clues_and_authorization(
    client, db, researcher_user, researcher_headers
):
    proj_resp = await client.post(
        "/api/v1/projects",
        json={"name": f"Matrix Project {uuid.uuid4().hex[:6]}"},
        headers=researcher_headers,
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    # Paper A: OGB-MolHIV + QM9 with ablation
    src_a = Source(type="file", name="Paper A.pdf", owner_id=researcher_user.id, processing_state="ready")
    # Paper B: OGB-MolHIV only, no ablation, no compute
    src_b = Source(type="file", name="Paper B.pdf", owner_id=researcher_user.id, processing_state="ready")
    db.add_all([src_a, src_b])
    await db.flush()

    db.add(
        SourceExtraction(
            source_id=src_a.id,
            status="ready",
            document_type="paper",
            structured_json={"bibliographic": {"year": 2025, "authors": ["Alice"]}},
            rendered_markdown=(
                "# Paper A\n\n## Method\nWe propose MethodA on OGB-MolHIV and QM9 compared against GIN.\n"
                "MethodA achieves ROC-AUC 85.1% on 2 H100 GPUs.\n\n"
                "### Ablation\nRemoving attention drops accuracy by 4.2%.\n\n"
                "## Limitations\nLimited to single-conformer inputs."
            ),
        )
    )
    db.add(
        Chunk(
            source_id=src_b.id,
            chunk_index=0,
            text=(
                "# Paper B\n\n## Method\nWe introduce MethodB evaluated on OGB-MolHIV versus GIN. "
                "MethodB reaches accuracy 80.3%."
            ),
        )
    )
    await materialize_source_asset(
        db=db,
        source=src_a,
        owner_id=researcher_user.id,
        origin_project_id=project_id,
        origin_session_id=None,
        visibility_scope="project",
        link_type="reference",
    )
    await materialize_source_asset(
        db=db,
        source=src_b,
        owner_id=researcher_user.id,
        origin_project_id=project_id,
        origin_session_id=None,
        visibility_scope="project",
        link_type="reference",
    )
    await db.commit()

    resp = await client.post(
        f"/api/v1/projects/{project_id}/literature-matrix",
        json={},
        headers=researcher_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["row_count"] == 2
    gap_kinds = {g["kind"] for g in data["gap_clues"]}
    assert "dataset_coverage" in gap_kinds
    assert "missing_ablation" in gap_kinds
    assert "QM9" in " ".join(g["summary"] for g in data["gap_clues"])
    assert "| Paper |" in data["markdown_table"]
    assert "source_id,Paper," in data["csv_content"]

    # Unauthorized outsider cannot access project matrix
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
    forbidden = await client.post(
        f"/api/v1/projects/{project_id}/literature-matrix",
        json={},
        headers=outsider_headers,
    )
    assert forbidden.status_code in (403, 404)


@pytest.mark.asyncio
async def test_promote_source_annotation_to_project_hypothesis(
    client, db, researcher_user, researcher_headers
):
    proj_resp = await client.post(
        "/api/v1/projects",
        json={"name": f"Promote Project {uuid.uuid4().hex[:6]}"},
        headers=researcher_headers,
    )
    assert proj_resp.status_code == 201
    project_id = proj_resp.json()["id"]

    source_text = "Equivariant attention improves out-of-distribution generalization by 6.4% on scaffold splits."
    src = Source(type="file", name="Attention Paper.pdf", owner_id=researcher_user.id, processing_state="ready")
    db.add(src)
    await db.flush()
    db.add(Chunk(source_id=src.id, chunk_index=0, text=source_text))
    await materialize_source_asset(
        db=db,
        source=src,
        owner_id=researcher_user.id,
        origin_project_id=project_id,
        origin_session_id=None,
        visibility_scope="project",
        link_type="reference",
    )
    await db.commit()

    # Create an annotation on the source
    ann_resp = await client.post(
        f"/api/v1/sources/{src.id}/annotations",
        json={
            "selected_text": source_text,
            "start_offset": 0,
            "end_offset": len(source_text),
            "note": "Test equivariant gating on our scaffold benchmark",
        },
        headers=researcher_headers,
    )
    assert ann_resp.status_code == 201
    annotation_id = ann_resp.json()["id"]

    # Promote annotation to a project Hypothesis card
    promote_resp = await client.post(
        f"/api/v1/sources/{src.id}/annotations/{annotation_id}/promote",
        json={
            "project_id": project_id,
            "target_type": "hypothesis",
            "title": "Equivariant gating improves scaffold OOD performance",
        },
        headers=researcher_headers,
    )
    assert promote_resp.status_code == 201
    promoted = promote_resp.json()
    assert promoted["project_id"] == project_id
    assert promoted["target_type"] == "hypothesis"
    assert promoted["provenance"]["source_id"] == src.id
    assert promoted["provenance"]["annotation_id"] == annotation_id
    assert promoted["provenance"]["quote"] == source_text

    # Verify ResearchObject exists in DB with provenance intact
    obj = await db.scalar(
        select(ResearchObject).where(ResearchObject.id == promoted["research_object_id"])
    )
    assert obj is not None
    assert obj.type == "hypothesis"
    assert obj.content_json["provenance"]["source_id"] == src.id
