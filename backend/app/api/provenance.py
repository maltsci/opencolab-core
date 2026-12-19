from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.projects import _get_project_for_user
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.research_ticket import ResearchTicket
from app.models.user import User
from app.schemas.provenance import (
    BibliographyImportRequest,
    BibliographyImportResponse,
    ProposalCanvasContextResponse,
    ProvenanceEntityType,
    ProvenanceResponse,
    SubmissionSelfCheckResponse,
)
from app.services.bibliography_io_service import (
    build_submission_self_check,
    import_bibliography_to_project,
)
from app.services.provenance_service import (
    get_entity_provenance,
    get_proposal_canvas_context,
)

router = APIRouter(tags=["provenance-and-publication"])


@router.get(
    "/projects/{project_id}/provenance/{entity_type}/{entity_id}",
    response_model=ProvenanceResponse,
)
async def get_project_entity_provenance(
    project_id: str,
    entity_type: ProvenanceEntityType,
    entity_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    return await get_entity_provenance(
        db,
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        user=user,
    )


@router.get(
    "/projects/{project_id}/superagent/proposal-context",
    response_model=ProposalCanvasContextResponse,
)
async def get_project_proposal_context(
    project_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    return await get_proposal_canvas_context(db, project_id=project_id, user=user)


@router.post(
    "/projects/{project_id}/library/import-bibliography",
    response_model=BibliographyImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_import_project_bibliography(
    project_id: str,
    body: BibliographyImportRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    return await import_bibliography_to_project(
        db,
        project_id=project_id,
        user=user,
        content=body.content,
        fmt=body.format,
    )


@router.get(
    "/projects/{project_id}/tickets/{ticket_id}/submission-check",
    response_model=SubmissionSelfCheckResponse,
)
async def get_ticket_submission_self_check(
    project_id: str,
    ticket_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    ticket = await db.scalar(
        select(ResearchTicket).where(
            ResearchTicket.id == ticket_id,
            ResearchTicket.project_id == project_id,
        )
    )
    if ticket is None:
        raise HTTPException(status_code=404, detail="Research ticket not found")
    return await build_submission_self_check(db, ticket=ticket)
