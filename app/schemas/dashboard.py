from pydantic import BaseModel

from .donation import DonationResponse


class AdminFundDashboardGoalResponse(BaseModel):
    goal: str
    goal_id: int
    current_amount: int
    target_amount: int
    progress: float
    status: str

class AdminFundDashboardResponse(BaseModel):
    income: int
    expense: int
    balance: int
    goal: list[AdminFundDashboardGoalResponse]
    recent_donations: list[DonationResponse]
    recent_expenses: list[DonationResponse]