from fastapi import FastAPI, Request
from starlette.responses import JSONResponse
from starlette.templating import Jinja2Templates


class AppError(Exception):
    """Base class for expected application errors."""

    status_code = 500
    default_detail = "An application error occurred."
    default_msg = "Internal server error"

    def __init__(
        self,
        detail: str | None = None,
        msg: str | None = None,
    ):
        self.detail = detail if detail else self.default_detail
        self.msg = msg if msg else self.default_msg

        super().__init__(self.detail, self.msg)


# System

class UnableToUpgradeAlembicError(AppError):
    status_code = 500
    default_detail = "Unable to upgrade database."

class UnableToFetchIPAddressError(AppError):
    status_code = 502
    default_detail = "Unable to fetch an IP address."
    default_msg = "Unable to fetch an IP address."


# Resources

class ResourceNotFoundError(AppError):
    status_code = 404
    default_detail = "The requested resource was not found."
    default_msg = "Not Found"


class ResourceAlreadyExistsError(AppError):
    status_code = 409
    default_detail = "The resource already exists."


class ResourceUnderConstructionError(AppError):
    status_code = 501
    default_detail = "Under construction or not implemented."
    default_msg = "This page is under construction or not implemented"

class UnprocessableEntityError(AppError):
    status_code = 422
    default_detail = "Unprocessable Entity."
    default_msg = "Unable to process the request."


# Authentication and authorization

class InvalidCredentialsError(AppError):
    status_code = 401
    default_detail = "Invalid username or password."


class AuthenticationRequiredError(AppError):
    status_code = 401
    default_detail = "Authentication is required."


class PermissionDeniedError(AppError):
    status_code = 403
    default_detail = "You do not have permission to perform this action."


# Business rules

class BusinessRuleViolationError(AppError):
    status_code = 409
    default_detail = "The operation violates a business rule."


class InvalidStateTransitionError(BusinessRuleViolationError):
    default_detail = "The requested state transition is not allowed."


class TransactionCancelledError(InvalidStateTransitionError):
    default_detail = "A cancelled transaction cannot be modified."


class GoalAlreadyEndedError(InvalidStateTransitionError):
    default_detail = "This operation is not allowed because the goal has ended."


# Bad server process

class DonationProcessingError(AppError):
    status_code = 500
    default_detail = "Donation processing failed."


# EXCEPTION HANDLER
# =================


def register_exception_handlers(
    app: FastAPI,
    templates: Jinja2Templates,
) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(
        _: Request,
        exc: AppError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )


    @app.exception_handler(ResourceUnderConstructionError)
    async def app_error_501_handler(
        request: Request,
        exc: ResourceUnderConstructionError,
    ):
        return templates.TemplateResponse(
            request=request,
            name="handlers/basic_handler.html",
            context={"exc": exc},
            status_code=exc.status_code
        )


    @app.exception_handler(ResourceNotFoundError)
    async def app_error_404_handler(
        request: Request,
        exc: ResourceNotFoundError,
    ):
        return templates.TemplateResponse(
            request=request,
            name="handlers/basic_handler.html",
            context={"exc": exc},
            status_code=exc.status_code
        )