from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import DonationStatus, DonationIO


class DonationBase(BaseModel):
    inx: int
    amount: int
    description: str | None
    created_at: datetime


class GetDonation(BaseModel):
    id: int


class UserDonationCreate(BaseModel):
    reporter: str | None = Field(default=None, max_length=50)
    amount: int = Field(gt=0)
    description: str | None = Field(default=None, max_length=500)
    payment_method: str | None = None

    @field_validator("reporter", mode="before")
    @classmethod
    def normalize_reporter(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    model_config = ConfigDict(
        extra="forbid",
    )


class AdminDonationCreate(UserDonationCreate):
    io: DonationIO = DonationIO.INCOME
    status: DonationStatus = DonationStatus.PENDING
    use_alternate_name: bool = False


class DonationResponse(DonationBase):
    reporter: str | None
    io: DonationIO
    status: DonationStatus
    handler: str

    model_config = ConfigDict(
        from_attributes=True,
    )


class DonationExpense(DonationBase):
    reporter: str
    pass


class DonationRecent(BaseModel):
    recent_donations: list[DonationResponse]
    recent_expenses: list[DonationExpense]

class DonationSumRecent(DonationRecent):
    income: int
    expense: int
    balance: int


class DonationUpdate(BaseModel):
    reporter: str | None = Field(default=None, min_length=1, max_length=50)
    amount: int | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=500)
    payment_method: str | None = Field(default=None, max_length=50)
    status: DonationStatus | None = None
    io: DonationIO | None = None

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DonationLeaderboard(BaseModel):
    username: str | None
    display_name: str | None
    rank: int
    amount: int
