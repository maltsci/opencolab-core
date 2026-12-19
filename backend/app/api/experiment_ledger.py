from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.projects import _get_project_for_user
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.experiment_run import ExperimentRun
from app.models.user import User
from app.schemas.experiment_ledger import (
    ExperimentComparisonResponse,
    ExperimentRunCreateRequest,
    ExperimentRunResponse,
    ExperimentRunUpdateRequest,
)
from app.services.experiment_ledger_service import (
    compare_experiment_runs,
    create_experiment_run,
    list_experiment_runs,
    serialize_run_response,
    update_experiment_run,
)

router = APIRouter(tags=["experiment-ledger"])


async def _load_run(
    project_id: str,
    run_id: str,
    db: AsyncSession,
) -> ExperimentRun:
    result = await db.execute(
        select(ExperimentRun)
        .options(selectinload(ExperimentRun.creator))
        .where(
            ExperimentRun.id == run_id,
            ExperimentRun.project_id == project_id,
        )
    )
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Experiment run not found")
    return run


@router.get(
    "/projects/{project_id}/experiments",
    response_model=list[ExperimentRunResponse],
)
async def get_project_experiments(
    project_id: str,
    track: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    ticket_id: str | None = Query(default=None),
    round_number: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    runs = await list_experiment_runs(
        db,
        project_id=project_id,
        track=track,
        status_filter=status_filter,
        ticket_id=ticket_id,
        round_number=round_number,
    )
    return [serialize_run_response(run) for run in runs]


@router.post(
    "/projects/{project_id}/experiments",
    response_model=ExperimentRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_project_experiment(
    project_id: str,
    body: ExperimentRunCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    run = await create_experiment_run(
        db,
        project_id=project_id,
        user=user,
        body=body,
        source_type="authenticated_upload",
    )
    await db.commit()
    return serialize_run_response(run)


@router.get(
    "/projects/{project_id}/experiments/compare",
    response_model=ExperimentComparisonResponse,
)
async def get_project_experiments_compare(
    project_id: str,
    run_ids: str | None = Query(
        default=None,
        description="Comma-separated experiment run IDs to compare; defaults to all completed runs.",
    ),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    parsed_ids = (
        [part.strip() for part in run_ids.split(",") if part.strip()]
        if run_ids
        else None
    )
    return await compare_experiment_runs(
        db,
        project_id=project_id,
        run_ids=parsed_ids,
    )


@router.get(
    "/projects/{project_id}/experiments/{run_id}",
    response_model=ExperimentRunResponse,
)
async def get_project_experiment_detail(
    project_id: str,
    run_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    run = await _load_run(project_id, run_id, db)
    return serialize_run_response(run)


@router.patch(
    "/projects/{project_id}/experiments/{run_id}",
    response_model=ExperimentRunResponse,
)
async def patch_project_experiment(
    project_id: str,
    run_id: str,
    body: ExperimentRunUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_project_for_user(project_id, user.id, db)
    run = await _load_run(project_id, run_id, db)
    updated = await update_experiment_run(db, run=run, user=user, body=body)
    await db.commit()
    return serialize_run_response(updated)


@router.delete(
    "/projects/{project_id}/experiments/{run_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_project_experiment(
    project_id: str,
    run_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project_for_user(project_id, user.id, db)
    run = await _load_run(project_id, run_id, db)
    is_privileged = user.role in {"admin", "pi"}
    if not is_privileged and run.created_by != user.id and project.owner_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the run creator, project owner, PI, or admin can delete an experiment run",
        )
    await db.delete(run)
    await db.commit()
