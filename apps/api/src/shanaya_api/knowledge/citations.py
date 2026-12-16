"""Structural citation validation only; factual support remains a human review."""

import re

_CITATION = re.compile(r"\[K(\d+)\]")
_CITATION_LIKE = re.compile(r"\[K[^\]]*\]", re.IGNORECASE)


class InvalidCitation(ValueError):
    pass


def validate_citations(text: str, selected_count: int) -> tuple[int, ...]:
    """Return cited 1-based reference numbers or reject unknown/malformed IDs."""
    matches = list(_CITATION.finditer(text))
    if len(matches) != len(_CITATION_LIKE.findall(text)):
        raise InvalidCitation("malformed_citation")
    cited = tuple(sorted({int(match.group(1)) for match in matches}))
    if any(number < 1 or number > selected_count for number in cited):
        raise InvalidCitation("unknown_citation")
    return cited
