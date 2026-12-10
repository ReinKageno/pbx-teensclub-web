from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import UserStatus


class UserRequestRegister(BaseModel):
    email: str
    username: str
    password: str

class TransmitSession(BaseModel):
    session_id: str

class UserLogMessageResponse(BaseModel):
    message: str


class AdminUserUpdate(BaseModel):
    """Fields an administrator may change on a user account."""

    username: str | None = Field(default=None, min_length=3, max_length=40)
    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    status: UserStatus | None = None

    @field_validator("username", "display_name", mode="before")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None or not isinstance(value, str):
            return value
        return value.strip()

    model_config = ConfigDict(extra="forbid")
