from enum import StrEnum


class KnowledgeCategory(StrEnum):
    ROMANCE_COMMUNICATION = "romance_communication"
    PLAYFUL_BANTER = "playful_banter"
    DEEP_CONNECTION = "deep_connection"
    LITERATURE_CULTURAL_HISTORY = "literature_cultural_history"
    CREATIVE_FICTION = "creative_fiction"
    EVERYDAY_INTERESTS = "everyday_interests"
    CONSENT_RELATIONSHIP_EDUCATION = "consent_relationship_education"
    MULTILINGUAL_CULTURAL_REFERENCES = "multilingual_cultural_references"


class KnowledgeContentType(StrEnum):
    FACTUAL_REFERENCE = "factual_reference"
    EDITORIAL_STYLE_EXAMPLE = "editorial_style_example"
    FICTIONAL_MATERIAL = "fictional_material"


class KnowledgeLanguage(StrEnum):
    ENGLISH = "en"
    HINDI = "hi"
    HINDI_LATIN = "hi-Latn"
    HINGLISH = "hinglish"
    GUJARATI = "gu"
    GUJARATI_LATIN = "gu-Latn"
    MARATHI = "mr"
    PUNJABI = "pa"
    BENGALI = "bn"
    TAMIL = "ta"
    TELUGU = "te"
    URDU = "ur"
    SPANISH = "es"
    FRENCH = "fr"
    GERMAN = "de"
    PORTUGUESE = "pt"
    ARABIC = "ar"
    MULTILINGUAL = "mul"


class SourceRightsStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"


class DocumentStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    DEPUBLISHED = "depublished"
    REMOVED = "removed"
