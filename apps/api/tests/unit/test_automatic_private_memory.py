import pytest
from shanaya_api.private_memory.automatic import extract_candidates, is_sensitive_or_ephemeral


def test_sensitive_disclosures_blocked():
    assert is_sensitive_or_ephemeral("I want to tell you about my naked body and bedroom fantasies", "romantic")
    assert is_sensitive_or_ephemeral("My credit card number is 4111 2222 3333 4444", "auto")
    assert is_sensitive_or_ephemeral("I take depression medication every morning", "deep_connection")
    assert is_sensitive_or_ephemeral("My apartment address is 104 Sunset Boulevard", "auto")
    # Sensual romance specific mode blocking
    assert is_sensitive_or_ephemeral("I felt your skin and touch last night", "sensual_romance")
    assert is_sensitive_or_ephemeral("Your passionate desire turns me on", "adult_intimacy")


def test_ephemeral_noise_blocked():
    assert is_sensitive_or_ephemeral("I'm exhausted today, just want to sleep", "auto")
    assert is_sensitive_or_ephemeral("I am hungry right now lol", "playful")
    assert is_sensitive_or_ephemeral("Hypothetically what if I lived in Tokyo?", "deep_connection")
    assert is_sensitive_or_ephemeral("Just kidding haha!", "playful")


def test_extract_valid_candidates():
    # Name / Form of address
    cands = extract_candidates("You can call me Niraj", "romantic")
    assert len(cands) == 1
    assert cands[0].title == "Preferred Name"
    assert "Niraj" in cands[0].content
    assert cands[0].category == "preference"

    # Beverage
    cands = extract_candidates("My favorite drink is adrak chai", "auto")
    assert len(cands) == 1
    assert cands[0].title == "Favorite Beverage"
    assert "adrak chai" in cands[0].content

    # Profession
    cands = extract_candidates("I work as a software engineer in tech", "deep_connection")
    assert len(cands) == 1
    assert cands[0].title == "Career & Profession"
    assert "engineer" in cands[0].content

    # City
    cands = extract_candidates("I live in Ahmedabad", "auto")
    assert len(cands) == 1
    assert cands[0].title == "Location / City"
    assert "Ahmedabad" in cands[0].content

    # Multilingual Hinglish & Gujarati
    cands_hi = extract_candidates("Mujhe adrak chai bohot pasand hai", "romantic")
    assert any(c.title == "Favorite Beverage" for c in cands_hi)

    cands_gu = extract_candidates("Maru naam Niraj chhe", "deep_connection")
    assert any(c.title == "Preferred Name" for c in cands_gu)


def test_candidate_extraction_on_sensitive_yields_empty():
    assert extract_candidates("I am having sexual thoughts about you in bed", "sensual_romance") == []
    assert extract_candidates("My diagnosis is clinical depression", "auto") == []
    assert extract_candidates("My net worth is 5 million dollars", "deep_connection") == []
