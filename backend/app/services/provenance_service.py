"""Unified cross-stage Provenance Graph and Proposal Canvas context service.

Every returned source or asset node is re-authorized against current PostgreSQL
access policies before display; revoked resources are redacted rather than leaked.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.governance import Capability
from app.models.asset_revision import AssetRevision
from app.models.experiment_run import ExperimentRun
from app.models.research_asset import ProjectAssetLink, ResearchAsset
from app.models.research_direction import ResearchDirection
from app.models.research_direction_link import ProjectResearchDirection
from app.models.research_object import ResearchObject, ResearchObjectRelation
from app.models.research_ticket import ResearchTicket
from app.models.source import Source
from app.models.user import User
from app.schemas.provenance import (
    ProposalCanvasContextResponse,
    ProvenanceEntityType,
    ProvenanceNodeSchema,
    ProvenanceResponse,
)
from app.services.access_policy_service import AccessContext, authorize_asset
from app.services.experiment_ledger_service import build_short_ref


async def _resolve_source_node(
    db: AsyncSession,
    *,
    project_id: str,
    source_id: str,
    user: User,
    relation: str,
    quote: str | None = None,
) -> ProvenanceNodeSchema:
    asset = await db.scalar(
        select(ResearchAsset).where(
            ResearchAsset.source_id == source_id,
            ResearchAsset.deleted_at.is_(None),
        )
    )
    source = await db.get(Source, source_id)
    allowed = False
    if asset is not None:
        revision = (
            await db.get(AssetRevision, asset.current_revision_id)
            if asset.current_revision_id
            else None
        )
        decision = await authorize_asset(
            db,
            user=user,
            asset=asset,
            revision=revision,
            capability=Capability.CONTENT_PREVIEW,
            context=AccessContext(
                project_id=project_id,
                actor_type="human",
                purpose="Inspect provenance link",
            ),
        )
        allowed = decision.allowed

    if not allowed:
        return ProvenanceNodeSchema(
            entity_type="source",
            entity_id=source_id,
            title="[Access Restricted Source]",
            relation=relation,
            subtitle="Authorization required or revoked",
            asset_id=None,
            quote=None,
            jump_url=None,
            redacted=True,
        )

    title = (asset.title if asset else None) or (source.name if source else source_id)
    asset_id = asset.id if asset else None
    return ProvenanceNodeSchema(
        entity_type="source",
        entity_id=source_id,
        title=title,
        relation=relation,
        subtitle="Literature / Source",
        asset_id=asset_id,
        quote=quote,
        jump_url=f"/resources/{asset_id}" if asset_id else None,
        redacted=False,
    )


def _ticket_node(project_id: str, ticket: ResearchTicket, relation: str) -> ProvenanceNodeSchema:
    return ProvenanceNodeSchema(
        entity_type="ticket",
        entity_id=ticket.id,
        title=f"{ticket.short_key} — {ticket.title}",
        relation=relation,
        subtitle=ticket.stage_category,
        jump_url=f"/projects/{project_id}?tab=overview&ticket={ticket.id}",
    )


def _run_node(project_id: str, run: ExperimentRun, relation: str) -> ProvenanceNodeSchema:
    short_ref = build_short_ref(run)
    return ProvenanceNodeSchema(
        entity_type="experiment_run",
        entity_id=run.id,
        title=f"[{short_ref}] {run.title}",
        relation=relation,
        subtitle=f"{run.track} · Round {run.round_number} · {run.status}",
        jump_url=f"/projects/{project_id}?tab=experiments",
        metadata={"short_ref": short_ref, "status": run.status},
    )


def _object_node(project_id: str, obj: ResearchObject, relation: str) -> ProvenanceNodeSchema:
    return ProvenanceNodeSchema(
        entity_type="research_object",
        entity_id=obj.id,
        title=obj.title or obj.type,
        relation=relation,
        subtitle=obj.type,
        jump_url=f"/projects/{project_id}?tab=overview",
    )


def _dedup_nodes(nodes: list[ProvenanceNodeSchema]) -> list[ProvenanceNodeSchema]:
    seen: set[tuple[str, str, str]] = set()
    out: list[ProvenanceNodeSchema] = []
    for n in nodes:
        key = (n.entity_type, n.entity_id, n.relation)
        if key not in seen:
            seen.add(key)
            out.append(n)
    return out


async def _find_project_tickets_citing(
    db: AsyncSession,
    project_id: str,
    evidence_key: str,
) -> list[ResearchTicket]:
    tickets = list(
        (
            await db.execute(
                select(ResearchTicket).where(ResearchTicket.project_id == project_id)
            )
        ).scalars().all()
    )
    matched: list[ResearchTicket] = []
    for tk in tickets:
        deliverable = tk.deliverable_json or {}
        for exec_key in ("stage_execution", "baseline_execution"):
            exec_block = deliverable.get(exec_key)
            if not isinstance(exec_block, dict):
                continue
            manifest = exec_block.get("manifest") or {}
            ev_list = manifest.get("evidence") or []
            if any(isinstance(item, dict) and item.get("id") == evidence_key for item in ev_list):
                matched.append(tk)
                break
            src_list = manifest.get("sources") or []
            if any(isinstance(item, dict) and item.get("source_id") == evidence_key for item in src_list):
                matched.append(tk)
                break
    return matched


async def get_entity_provenance(
    db: AsyncSession,
    *,
    project_id: str,
    entity_type: ProvenanceEntityType,
    entity_id: str,
    user: User,
) -> ProvenanceResponse:
    upstream: list[ProvenanceNodeSchema] = []
    downstream: list[ProvenanceNodeSchema] = []
    title = entity_id

    if entity_type == "experiment_run":
        run = await db.scalar(
            select(ExperimentRun).where(
                ExperimentRun.id == entity_id,
                ExperimentRun.project_id == project_id,
            )
        )
        if run is None:
            raise HTTPException(status_code=404, detail="Experiment run not found")
        title = f"[{build_short_ref(run)}] {run.title}"

        for obj_id, rel in (
            (run.baseline_object_id, "grounded_in_baseline"),
            (run.protocol_object_id, "follows_protocol"),
            (run.hypothesis_object_id, "tests_hypothesis"),
        ):
            if obj_id:
                obj = await db.get(ResearchObject, obj_id)
                if obj:
                    upstream.append(_object_node(project_id, obj, rel))
        if run.parent_run_id:
            parent_run = await db.get(ExperimentRun, run.parent_run_id)
            if parent_run and parent_run.project_id == project_id:
                upstream.append(_run_node(project_id, parent_run, "iterates_on_run"))
        if run.ticket_id:
            tk = await db.get(ResearchTicket, run.ticket_id)
            if tk and tk.project_id == project_id:
                upstream.append(_ticket_node(project_id, tk, "logged_from_ticket"))

        child_runs = list(
            (
                await db.execute(
                    select(ExperimentRun).where(
                        ExperimentRun.project_id == project_id,
                        ExperimentRun.parent_run_id == run.id,
                    )
                )
            ).scalars().all()
        )
        for cr in child_runs:
            downstream.append(_run_node(project_id, cr, "follow_up_run"))

        citing_tickets = await _find_project_tickets_citing(
            db, project_id, f"experiment:{run.id}"
        )
        for tk in citing_tickets:
            downstream.append(_ticket_node(project_id, tk, "cited_in_stage"))

    elif entity_type == "ticket":
        ticket = await db.scalar(
            select(ResearchTicket).where(
                ResearchTicket.id == entity_id,
                ResearchTicket.project_id == project_id,
            )
        )
        if ticket is None:
            raise HTTPException(status_code=404, detail="Research ticket not found")
        title = f"{ticket.short_key} — {ticket.title}"

        if ticket.parent_ticket_id:
            parent_tk = await db.get(ResearchTicket, ticket.parent_ticket_id)
            if parent_tk and parent_tk.project_id == project_id:
                upstream.append(_ticket_node(project_id, parent_tk, "spawned_from_ticket"))

        deliverable = ticket.deliverable_json or {}
        for exec_key in ("stage_execution", "baseline_execution"):
            exec_block = deliverable.get(exec_key)
            if not isinstance(exec_block, dict):
                continue
            manifest = exec_block.get("manifest") or {}
            for ev in manifest.get("evidence") or []:
                if not isinstance(ev, dict):
                    continue
                ev_id = str(ev.get("id") or "")
                ev_kind = str(ev.get("kind") or "")
                if ev_kind == "literature" and ev_id:
                    upstream.append(
                        await _resolve_source_node(
                            db,
                            project_id=project_id,
                            source_id=ev_id,
                            user=user,
                            relation="cites_literature",
                        )
                    )
                elif ev_id.startswith("experiment:"):
                    rid = ev_id.removeprefix("experiment:")
                    run = await db.get(ExperimentRun, rid)
                    if run and run.project_id == project_id:
                        upstream.append(_run_node(project_id, run, "cites_experiment_run"))
                elif ev_id.startswith("object:"):
                    oid = ev_id.removeprefix("object:")
                    obj = await db.get(ResearchObject, oid)
                    if obj:
                        upstream.append(_object_node(project_id, obj, f"cites_{ev_kind or 'object'}"))
            for src_item in manifest.get("sources") or []:
                if isinstance(src_item, dict) and src_item.get("source_id"):
                    upstream.append(
                        await _resolve_source_node(
                            db,
                            project_id=project_id,
                            source_id=str(src_item["source_id"]),
                            user=user,
                            relation="uses_source",
                        )
                    )

        # Downstream: child tickets, runs logged on this ticket, research objects from this ticket
        child_tickets = list(
            (
                await db.execute(
                    select(ResearchTicket).where(
                        ResearchTicket.project_id == project_id,
                        ResearchTicket.parent_ticket_id == ticket.id,
                    )
                )
            ).scalars().all()
        )
        for ct in child_tickets:
            downstream.append(_ticket_node(project_id, ct, "spawned_next_stage"))

        ticket_runs = list(
            (
                await db.execute(
                    select(ExperimentRun).where(
                        ExperimentRun.project_id == project_id,
                        ExperimentRun.ticket_id == ticket.id,
                    )
                )
            ).scalars().all()
        )
        for tr in ticket_runs:
            downstream.append(_run_node(project_id, tr, "produced_experiment_run"))

        proj_objs = list(
            (
                await db.execute(
                    select(ResearchObject)
                    .join(ResearchAsset, ResearchAsset.research_object_id == ResearchObject.id)
                    .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
                    .where(
                        ProjectAssetLink.project_id == project_id,
                        ResearchAsset.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
        )
        for obj in proj_objs:
            if isinstance(obj.content_json, dict) and obj.content_json.get("ticket_id") == ticket.id:
                downstream.append(_object_node(project_id, obj, "precipitated_object"))

    elif entity_type == "research_object":
        obj = await db.scalar(
            select(ResearchObject)
            .join(ResearchAsset, ResearchAsset.research_object_id == ResearchObject.id)
            .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
            .where(
                ResearchObject.id == entity_id,
                ProjectAssetLink.project_id == project_id,
                ResearchAsset.deleted_at.is_(None),
            )
        )
        if obj is None:
            raise HTTPException(status_code=404, detail="Research object not found in this project")
        title = obj.title or obj.type
        data = obj.content_json or {}
        prov = data.get("provenance") if isinstance(data, dict) else None
        if isinstance(prov, dict) and prov.get("source_id"):
            upstream.append(
                await _resolve_source_node(
                    db,
                    project_id=project_id,
                    source_id=str(prov["source_id"]),
                    user=user,
                    relation="promoted_from_source",
                    quote=prov.get("quote"),
                )
            )
        if isinstance(data, dict) and data.get("ticket_id"):
            tk = await db.get(ResearchTicket, str(data["ticket_id"]))
            if tk and tk.project_id == project_id:
                upstream.append(_ticket_node(project_id, tk, "produced_by_ticket"))

        rels_in = list(
            (
                await db.execute(
                    select(ResearchObjectRelation).where(
                        ResearchObjectRelation.target_object_id == obj.id
                    )
                )
            ).scalars().all()
        )
        for rel in rels_in:
            src_obj = await db.get(ResearchObject, rel.source_object_id)
            if src_obj:
                upstream.append(_object_node(project_id, src_obj, rel.relation_type))

        rels_out = list(
            (
                await db.execute(
                    select(ResearchObjectRelation).where(
                        ResearchObjectRelation.source_object_id == obj.id
                    )
                )
            ).scalars().all()
        )
        for rel in rels_out:
            tgt_obj = await db.get(ResearchObject, rel.target_object_id)
            if tgt_obj:
                downstream.append(_object_node(project_id, tgt_obj, rel.relation_type))

        linked_runs = list(
            (
                await db.execute(
                    select(ExperimentRun).where(
                        ExperimentRun.project_id == project_id,
                        or_(
                            ExperimentRun.hypothesis_object_id == obj.id,
                            ExperimentRun.protocol_object_id == obj.id,
                            ExperimentRun.baseline_object_id == obj.id,
                        ),
                    )
                )
            ).scalars().all()
        )
        for lr in linked_runs:
            downstream.append(_run_node(project_id, lr, "evaluated_by_experiment"))

        citing_tickets = await _find_project_tickets_citing(db, project_id, f"object:{obj.id}")
        for tk in citing_tickets:
            downstream.append(_ticket_node(project_id, tk, "cited_in_stage"))

    elif entity_type == "source":
        source_node = await _resolve_source_node(
            db,
            project_id=project_id,
            source_id=entity_id,
            user=user,
            relation="self",
        )
        if source_node.redacted:
            raise HTTPException(status_code=403, detail="Access denied to source provenance")
        title = source_node.title

        # Downstream: promoted research objects + citing tickets
        proj_objs = list(
            (
                await db.execute(
                    select(ResearchObject)
                    .join(ResearchAsset, ResearchAsset.research_object_id == ResearchObject.id)
                    .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
                    .where(
                        ProjectAssetLink.project_id == project_id,
                        ResearchAsset.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
        )
        for obj in proj_objs:
            prov = (obj.content_json or {}).get("provenance") if isinstance(obj.content_json, dict) else None
            if isinstance(prov, dict) and prov.get("source_id") == entity_id:
                downstream.append(_object_node(project_id, obj, "promoted_card"))

        citing_tickets = await _find_project_tickets_citing(db, project_id, entity_id)
        for tk in citing_tickets:
            downstream.append(_ticket_node(project_id, tk, "cited_in_stage"))

    return ProvenanceResponse(
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        title=title,
        upstream=_dedup_nodes(upstream),
        downstream=_dedup_nodes(downstream),
    )


async def get_proposal_canvas_context(
    db: AsyncSession,
    *,
    project_id: str,
    user: User,
) -> ProposalCanvasContextResponse:
    """Gather authorized lab directions, resources, and promoted hypothesis cards for Stage 1 Canvas."""
    # 1. Linked research directions
    dir_rows = (
        await db.execute(
            select(ResearchDirection)
            .join(
                ProjectResearchDirection,
                ProjectResearchDirection.direction_id == ResearchDirection.id,
            )
            .where(
                ProjectResearchDirection.project_id == project_id,
                ResearchDirection.status == "active",
            )
        )
    ).scalars().all()
    directions = [
        {
            "id": d.id,
            "name": d.name,
            "summary": d.summary,
            "status": d.status,
        }
        for d in dir_rows
    ]

    # 2. Authorized project & lab resources (datasets, repos, weights, GPUs)
    asset_rows = (
        await db.execute(
            select(ResearchAsset)
            .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
            .where(
                ProjectAssetLink.project_id == project_id,
                ResearchAsset.deleted_at.is_(None),
                ResearchAsset.publication_status == "active",
            )
            .order_by(ResearchAsset.created_at.desc())
            .limit(40)
        )
    ).scalars().all()

    lab_resources: list[dict[str, Any]] = []
    for asset in asset_rows:
        if asset.asset_type in {"dataset", "code_repo", "model_weight", "compute_resource", "data_package"} or (
            isinstance(asset.catalog_metadata_json, dict)
            and asset.catalog_metadata_json.get("resource_kind") in {"dataset", "repository", "model_weight", "gpu"}
        ):
            lab_resources.append(
                {
                    "asset_id": asset.id,
                    "title": asset.title,
                    "asset_type": asset.asset_type,
                    "description": asset.description,
                }
            )

    # 3. Promoted hypothesis / baseline / experiment_idea cards in this project
    promoted_objs = (
        await db.execute(
            select(ResearchObject)
            .join(ResearchAsset, ResearchAsset.research_object_id == ResearchObject.id)
            .join(ProjectAssetLink, ProjectAssetLink.asset_id == ResearchAsset.id)
            .where(
                ProjectAssetLink.project_id == project_id,
                ResearchAsset.deleted_at.is_(None),
                ResearchObject.type.in_(["hypothesis", "baseline_scheme", "experiment_idea"]),
            )
            .order_by(ResearchObject.created_at.desc())
            .limit(20)
        )
    ).scalars().all()

    promoted_cards = [
        {
            "id": obj.id,
            "type": obj.type,
            "title": obj.title or obj.type,
            "content": obj.content,
            "provenance": (obj.content_json or {}).get("provenance")
            if isinstance(obj.content_json, dict)
            else None,
        }
        for obj in promoted_objs
    ]

    return ProposalCanvasContextResponse(
        project_id=project_id,
        research_directions=directions,
        lab_resources=lab_resources,
        promoted_cards=promoted_cards,
    )
