from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorDetail(Schema):
    code: str
    location: list[str | int] = Field(default_factory=list)


class ErrorInfo(Schema):
    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)
    request_id: str


class ErrorResponse(Schema):
    error: ErrorInfo


class HealthResponse(Schema):
    status: Literal["ok"] = "ok"


class DependencyChecks(Schema):
    database: Literal["ok", "unavailable"]
    migrations: Literal["ok", "not_current", "unavailable"]
    redis: Literal["ok", "unavailable"]


class ReadyResponse(Schema):
    status: Literal["ready", "degraded"]
    checks: DependencyChecks
