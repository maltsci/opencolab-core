from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.projects import _get_project_for_user
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.literature_matrix import (
    LiteratureMatrixRequest,
    LiteratureMatrixResponse,
)
from app.services.literature_matrix_service import build_project_literature_matrix

router = APIRouter(tags=["literature-matrix"])


@router.post(
    "/projects/{project_id}/literature-matrix",
    response_model=LiteratureMatrixResponse,
)
async def post_project_literature_matrix(
    project_id: str,
    body: LiteratureMatrixRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    return await build_project_literature_matrix(
        db,
        project_id=project_id,
        user=user,
        source_ids=body.source_ids or None,
    )
