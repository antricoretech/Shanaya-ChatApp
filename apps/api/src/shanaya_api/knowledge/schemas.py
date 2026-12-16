from pydantic import AnyUrl, BaseModel, ConfigDict, Field, field_validator

from shanaya_api.knowledge.taxonomy import KnowledgeCategory, KnowledgeContentType, KnowledgeLanguage


class SourceRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=300)
    author_or_publisher: str = Field(min_length=2, max_length=300)
    provenance_uri: str = Field(min_length=5, max_length=1000)
    original_edition: str | None = Field(default=None, max_length=300)
    translator: str | None = Field(default=None, max_length=300)
    translation_rights_status: str = Field(default="unknown", pattern="^(unknown|approved|not_applicable|rejected)$")
    translation_rights_evidence_uri: str | None = Field(default=None, max_length=1000)
    license_identifier: str | None = Field(default=None, max_length=160)
    license_evidence_uri: str | None = Field(default=None, max_length=1000)

    @field_validator("provenance_uri", "license_evidence_uri", "translation_rights_evidence_uri")
    @classmethod
    def require_provenance(cls, value):
        if value is None:
            return value
        if not value.startswith(("https://", "http://", "internal://")):
            raise ValueError("provenance_uri_must_be_http_or_internal")
        if "\n" in value or "\r" in value:
            raise ValueError("invalid_provenance_uri")
        return value


class DocumentRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    external_key: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=2, max_length=500)
    language: KnowledgeLanguage
    category: KnowledgeCategory
    content_type: KnowledgeContentType
