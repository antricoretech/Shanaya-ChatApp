"""Unit tests for Knowledge Library v1 selective retrieval policy and citation validation."""

import pytest
from shanaya_api.knowledge.citations import InvalidCitation, validate_citations
from shanaya_api.knowledge.policy import should_retrieve


class TestSelectiveRetrievalPolicy:
    """Validate that should_retrieve() discriminates casual chat from factual/knowledge queries."""

    @pytest.mark.parametrize(
        "query",
        [
            "hi",
            "hello",
            "Hey",
            "good morning",
            "good night",
            "how are you",
            "how are you doing?",
            "what's up",
            "who are you?",
            "what is your name?",
            "I miss you",
            "love you",
            "thank you",
            "नमस्ते",
            "हाय",
            "शुभ रात्रि",
            "धन्यवाद",
            "कैसे हो",
            "तुम कैसी हो?",
            "kem cho",
            "કેમ છો",
        ],
    )
    def test_casual_queries_skip_retrieval(self, query: str):
        assert should_retrieve(query) is False, f"Expected casual query '{query}' to skip retrieval"

    @pytest.mark.parametrize(
        "query",
        [
            "What is the history of film noir cinema?",
            "Can you explain the meaning of Shakespeare's Sonnet 116?",
            "How do healthy couples establish personal boundaries?",
            "What is the origin of Urdu shayari?",
            "Tell me about the culture of tea ceremonies.",
            "kya aap kavita ka arth samjha sakte ho?",
            "healthy relationship boundaries kya hoti hain?",
            "संस्कृति और इतिहास के बारे में समझाओ",
        ],
    )
    def test_factual_and_knowledge_queries_trigger_retrieval(self, query: str):
        assert should_retrieve(query) is True, f"Expected knowledge query '{query}' to trigger retrieval"

    def test_empty_or_oversized_queries_skip_retrieval(self):
        assert should_retrieve("") is False
        assert should_retrieve("   ") is False
        assert should_retrieve("what " * 3000) is False


class TestCitationValidation:
    """Validate citation syntax parsing and boundary enforcement."""

    def test_valid_citations_parsed_correctly(self):
        text = "According to classical poetry [K1], love is an ever-fixed mark [K2]."
        assert validate_citations(text, 2) == (1, 2)

    def test_duplicate_citations_deduplicated(self):
        text = "First point [K1] and repeated reference [K1]."
        assert validate_citations(text, 1) == (1,)

    def test_text_without_citations_returns_empty_tuple(self):
        text = "This is a warm conversational response without any factual citations."
        assert validate_citations(text, 5) == ()

    def test_out_of_range_citation_raises_unknown_citation(self):
        text = "According to source [K3], this fact is supported."
        with pytest.raises(InvalidCitation, match="unknown_citation"):
            validate_citations(text, 2)

    def test_zero_citation_number_raises_unknown_citation(self):
        text = "According to source [K0], this is invalid."
        with pytest.raises(InvalidCitation, match="unknown_citation"):
            validate_citations(text, 2)

    def test_malformed_citation_raises_malformed_citation(self):
        text = "Here is an improper citation tag [Kinvalid]."
        with pytest.raises(InvalidCitation, match="malformed_citation"):
            validate_citations(text, 2)
