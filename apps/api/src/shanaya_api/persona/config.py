import hashlib
from enum import StrEnum
from importlib.resources import files
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from shanaya_api.schemas.conversations import Mode

Version = Annotated[str, StringConstraints(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]


class ImmutableModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


class ResponseStyle(StrEnum):
    BALANCED = "balanced"
    ROMANTIC = "romantic"
    PLAYFUL = "playful"
    DEEP_CONNECTION = "deep_connection"
    SENSUAL_ROMANCE = "sensual_romance"
    ADULT_INTIMACY = "adult_intimacy"


class StyleGuide(ImmutableModel):
    style: ResponseStyle
    instruction: str = Field(min_length=1, repr=False)


class LanguageGuide(ImmutableModel):
    language: Literal["en", "hi", "hinglish", "gu"]
    instruction: str = Field(min_length=1, repr=False)


class IllustrativeExample(ImmutableModel):
    language: Literal["en", "hi", "hinglish", "gu"]
    script: Literal["latin", "devanagari", "gujarati"]
    text: str = Field(min_length=1, max_length=500, repr=False)
    review: Literal["agent-reviewed; native review pending"]


class PersonaConfig(ImmutableModel):
    schema_version: Literal[1, 2]
    persona_id: Literal["shanaya"]
    persona_version: Version
    prompt_version: Version
    policy_version: Version
    selector_version: Version
    name: Literal["Shanaya"]
    identity: Literal["fictional_ai_companion"]
    traits: tuple[str, ...] = Field(min_length=1)
    languages: tuple[Literal["en", "hi", "hinglish", "gu"], ...]
    selectable_modes: tuple[Mode, ...]
    canonical_instruction: str = Field(min_length=1, repr=False)
    safety_instruction: str = Field(min_length=1, repr=False)
    style_guides: tuple[StyleGuide, ...]
    language_guides: tuple[LanguageGuide, ...] = ()
    illustrative_examples: tuple[IllustrativeExample, ...] = ()
    # Missing means the exact legacy resolver. Only new assets opt into a fix.
    language_resolver_version: Literal['1.0.0','1.1.0'] | None = None
    continuity_turns: int = Field(ge=0, le=3)
    continuity_gap_seconds: int = Field(ge=60, le=86400)

    @model_validator(mode="after")
    def complete_sets(self):
        if self.schema_version == 1 and (
            self.language_guides or self.illustrative_examples or self.language_resolver_version is not None
        ):
            raise ValueError("Legacy assets cannot contain new guidance")
        if self.schema_version == 2 and (
            len(self.language_guides) != 4
            or {g.language for g in self.language_guides}
            != {"en", "hi", "hinglish", "gu"}
        ):
            raise ValueError("Four versioned language guides required")
        if len(self.selectable_modes) not in (4, 5, 6) or (
            set(self.selectable_modes) != {Mode.AUTO, Mode.ROMANTIC, Mode.PLAYFUL, Mode.DEEP_CONNECTION}
            and set(self.selectable_modes) != {Mode.AUTO, Mode.ROMANTIC, Mode.PLAYFUL, Mode.DEEP_CONNECTION, Mode.SENSUAL_ROMANCE}
            and set(self.selectable_modes) != set(Mode)
        ):
            raise ValueError("Exactly the approved selectable modes are required")
        if len(self.style_guides) not in (4, 5, 6) or (
            {v.style for v in self.style_guides} != {ResponseStyle.BALANCED, ResponseStyle.ROMANTIC, ResponseStyle.PLAYFUL, ResponseStyle.DEEP_CONNECTION}
            and {v.style for v in self.style_guides} != {ResponseStyle.BALANCED, ResponseStyle.ROMANTIC, ResponseStyle.PLAYFUL, ResponseStyle.DEEP_CONNECTION, ResponseStyle.SENSUAL_ROMANCE}
            and {v.style for v in self.style_guides} != set(ResponseStyle)
        ):
            raise ValueError("Exactly the approved internal response styles are required")
        if len(self.languages) != 4 or set(self.languages) != {
            "en",
            "hi",
            "hinglish",
            "gu",
        }:
            raise ValueError("All four approved language varieties are required")
        return self

    def guide(self, style: ResponseStyle) -> str:
        return next(
            item.instruction for item in self.style_guides if item.style == style
        )

    @property
    def fingerprint(self) -> str:
        exclude={"language_guides", "illustrative_examples"} if self.schema_version == 1 else set()
        if self.language_resolver_version is None:
            exclude.add('language_resolver_version')
        data = self.model_dump_json(exclude=exclude)
        return hashlib.sha256(data.encode()).hexdigest()


# Legacy no-argument loading stays reproducible; API selects settings.persona_release.
ACTIVE_RELEASE = "baseline"
ASSETS = {
    "baseline": "shanaya.v1.json",
    "instructions": "shanaya.v1.1.json",
    "examples": "shanaya.v1.2-experimental.json",
    "compact": "shanaya.v1.3-compact.json",
    "stabilization": "shanaya.v1.4-stabilization.json",
    "grounded": "shanaya.v1.5-grounded.json",
    "romantic-noir": "shanaya.v1.6-romantic-noir.json",
    "sensual-romance": "shanaya.v1.7-sensual-romance.json",
    "all-modes": "shanaya.v1.8-all-modes.json",
}


def load_persona(release=None) -> PersonaConfig:
    # Packaged, reviewed asset only: clients cannot select a filename or prompt.
    release = release or ACTIVE_RELEASE
    if release not in ASSETS:
        raise ValueError("Unknown packaged persona release")
    asset = files("shanaya_api.persona").joinpath("assets/" + ASSETS[release])
    return PersonaConfig.model_validate_json(asset.read_text(encoding="utf-8"))
