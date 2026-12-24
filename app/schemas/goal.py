
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import GoalStatus


class GoalBase(BaseModel):
    name: str
    description: str | None = None
    target_amount: int
    start_date: date
    end_date: date | None = None

class GoalCreate(GoalBase):
    target_amount: int = Field(gt=0)

    @model_validator(mode='after')
    def validate_dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date")
        return self
    pass

class GoalResponse(GoalBase):
    created_at: datetime
    status: GoalStatus
    id: int

    model_config = ConfigDict(
        from_attributes=True,
    )

class GoalProgressResponse(GoalResponse):
    current_amount: int
    progress: float
