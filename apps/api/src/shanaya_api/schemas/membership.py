from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field
from shanaya_api.schemas.foundation import Schema


PlanCode = Literal["free", "premium", "premium_plus"]


class PlanOutput(Schema):
    code: PlanCode
    name: str
    price_inr_example: int = Field(ge=0)
    photo_unlocks_per_period: int = Field(ge=0)
    video_unlocks_per_period: int = Field(ge=0)
    features: list[str]


class UsageOutput(Schema):
    photos_used: int = Field(ge=0)
    videos_used: int = Field(ge=0)
    photos_limit: int = Field(ge=0)
    videos_limit: int = Field(ge=0)


class MembershipOutput(Schema):
    recorded_plan: PlanCode
    plan: PlanOutput
    status: Literal["active", "past_due", "cancelled", "expired"]
    payment_status: Literal["not_required", "simulated_success", "simulated_failure"]
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool
    usage: UsageOutput
    billing_simulator_enabled: bool


class MembershipPlansOutput(Schema):
    plans: list[PlanOutput]
    billing_simulator_enabled: bool


class SimulatorSwitchInput(Schema):
    plan_code: PlanCode
    client_event_id: UUID


class SimulatorEventInput(Schema):
    client_event_id: UUID


class MediaUnlockOutput(Schema):
    media_id: UUID
    unlocked_at: datetime
    plan_code: PlanCode
    usage: UsageOutput
