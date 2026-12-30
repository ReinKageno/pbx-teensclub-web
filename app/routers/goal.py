import logging
from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app import templates
from app.database import get_db
from app.dependencies import common_id_limit_parameters
from app.functions import get_current_admin
from app.functions.donation_services import (
    goal_calculator,
    goal_status_for_dates,
    refresh_goal_statuses,
)
from app.models import Goal, Users
from app.schemas.goal import GoalCreate, GoalProgressResponse, GoalResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/goal",
    tags=["Donation"],
)


@router.get("/new", include_in_schema=False)
def new_goal_page(
    request: Request,
    user: Users = Depends(get_current_admin),
):
    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard_admin.goal_new.html",
        context={
            "current_user": {"display_name": user.username, "role": "Administrator"},
            "current_year": datetime.now(timezone.utc).year,
            "today": date.today().isoformat(),
        },
    )


@router.get("/{goal_id}/edit", include_in_schema=False)
def edit_goal_page(
    goal_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Users = Depends(get_current_admin),
):
    goal = db.get(Goal, goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found")
    return templates.TemplateResponse(
        request=request,
        name="dashboard/dashboard_admin.goal_new.html",
        context={
            "current_user": {"display_name": user.username, "role": "Administrator"},
            "current_year": datetime.now(timezone.utc).year,
            "goal": goal,
        },
    )


@router.post("/new", response_model=GoalResponse)
def create_goal(
    goal: GoalCreate,
    db: Session = Depends(get_db),
    _: Users = Depends(get_current_admin),
):
    db_goal = Goal(
        name=goal.name,
        description=goal.description,
        target_amount=goal.target_amount,
        start_date=goal.start_date,
        end_date=goal.end_date,
        status=goal_status_for_dates(goal.start_date, goal.end_date),
    )

    db.add(db_goal)
    db.flush()
    refresh_goal_statuses(db)
    db.commit()
    db.refresh(db_goal)

    return db_goal


@router.put("/{goal_id}", response_model=GoalResponse)
def update_goal(
    goal_id: int,
    goal: GoalCreate,
    db: Session = Depends(get_db),
    _: Users = Depends(get_current_admin),
):
    db_goal = db.get(Goal, goal_id)
    if db_goal is None:
        raise HTTPException(status_code=404, detail="Goal not found")

    db_goal.name = goal.name
    db_goal.description = goal.description
    db_goal.target_amount = goal.target_amount
    db_goal.start_date = goal.start_date
    db_goal.end_date = goal.end_date
    db_goal.status = goal_status_for_dates(goal.start_date, goal.end_date)
    db.flush()
    refresh_goal_statuses(db)
    db.commit()
    db.refresh(db_goal)
    return db_goal


@router.get("", response_model=list[GoalProgressResponse] | GoalProgressResponse)
def goal_list(
    commons: Annotated[dict, Depends(common_id_limit_parameters)],
    db: Session = Depends(get_db),
):
    target_id = commons["target_id"]
    if target_id is not None:
        goals = goal_calculator(db, extract_history=True, goal_id=target_id)
        goal = next((item for item in goals if item["goal_id"] == target_id), None)
        if goal is None:
            raise HTTPException(status_code=404, detail="Goal not found")
        return goal

    goals = goal_calculator(
        db,
        extract_history=True,
        limit=commons["limit"],
    )
    if not goals:
        raise HTTPException(
            status_code=404,
            detail="No goals found",
        )

    return goals
