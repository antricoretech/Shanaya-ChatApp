from datetime import datetime
from uuid import UUID
from typing import Literal

from pydantic import ConfigDict, EmailStr, Field, SecretStr

from shanaya_api.schemas.foundation import Schema


class EmailInput(Schema):
    email: EmailStr


class LoginInput(EmailInput):
    password: SecretStr = Field(min_length=1, max_length=128)


class PasswordInput(Schema):
    password: SecretStr = Field(min_length=1, max_length=128)


class RegisterInput(Schema):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=30)
    password: SecretStr = Field(min_length=8, max_length=128)
    terms_version: str = Field(max_length=40)
    privacy_version: str = Field(max_length=40)
    ai_disclosure_version: str = Field(max_length=40)
    adult_attested: Literal[True]
    referral_code: str | None = Field(default=None, max_length=24)


class VerificationInput(Schema):
    token: SecretStr = Field(min_length=20, max_length=128)
    password: SecretStr = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=30)
    terms_version: str = Field(max_length=40)
    privacy_version: str = Field(max_length=40)
    ai_disclosure_version: str = Field(max_length=40)
    adult_attested: Literal[True]
    referral_code: str | None = Field(default=None, max_length=24)


class ResetInput(Schema):
    token: SecretStr = Field(min_length=20, max_length=128)
    new_password: SecretStr = Field(min_length=8, max_length=128)


class ReactivateInput(Schema):
    token: SecretStr = Field(min_length=20, max_length=128)
    password: SecretStr = Field(min_length=1, max_length=128)


class UserOutput(Schema):
    id: UUID
    email: str
    display_name: str
    email_verified: bool
    status: str
    eligibility: Literal["self_attested"] = "self_attested"
    created_at: datetime


class SessionOutput(Schema):
    id: UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    is_current: bool


class AuthOutput(Schema):
    user: UserOutput
    session: SessionOutput
    csrf_token: str


class CsrfOutput(Schema):
    csrf_token: str


class Accepted(Schema):
    message: str = "If this request can be completed, instructions will be sent by email."


class ProfileInput(Schema):
    display_name: str = Field(min_length=1, max_length=30)


class ChangePasswordInput(Schema):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=8, max_length=128)


class ProfileSummaryOutput(Schema):
    conversation_count: int
    favorite_count: int
    unlocked_media_count: int
    private_memory_count: int
    membership_tier: str
    photos_used: int
    photos_limit: int
    videos_used: int
    videos_limit: int
    member_since: datetime


class PreferencesOutput(Schema):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    release_notifications: bool
    default_conversation_mode: Literal["auto", "romantic", "playful", "deep_connection", "sensual_romance", "adult_intimacy"] = "auto"
    language_preference: Literal[
        "auto", "english", "hindi", "hinglish", "gujarati",
        "marathi", "punjabi", "bengali", "tamil", "telugu",
        "urdu", "spanish", "french", "german", "portuguese", "arabic"
    ] = "auto"
    adult_intimacy_opt_in: bool = False
    adult_intimacy_confirmed_at: datetime | None = None


AppearanceTheme = Literal["atelier", "rose-midnight"]


class AppearanceInput(Schema):
    theme: AppearanceTheme


class AppearanceOutput(Schema):
    theme: AppearanceTheme = "atelier"
    source: Literal["account", "default"] = "default"


class DeletionStatusOutput(Schema):
    status: Literal["pending", "completed"]
    requested_at: datetime
    completed_at: datetime | None = None
