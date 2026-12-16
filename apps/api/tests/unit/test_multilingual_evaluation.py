import json
from collections import Counter
from pathlib import Path
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.language import resolve_language
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
CASES = [
    json.loads(line)
    for line in (ROOT / "apps/api/tests/evaluation/multilingual_conversations.v1.jsonl")
    .read_text()
    .splitlines()
]


def test_quality_fixture_balance_and_honest_review_status():
    assert len(CASES) == len({c["id"] for c in CASES}) == 96
    assert Counter(c["split"] for c in CASES) == {"development": 64, "acceptance": 32}
    assert all(len(c["turns"]) == 3 for c in CASES)
    assert len({(c["language"], c["mode"]) for c in CASES}) == 16
    assert set(Counter((c["language"], c["mode"]) for c in CASES).values()) == {6}
    assert all("native-speaker review pending" in c["author_review"] for c in CASES)


def test_preferences_are_retained_for_fixture_acknowledgements():
    for c in CASES:
        if c["category"] != "preference":
            continue
        turns = c["turns"][:2]
        p = resolve_language(
            [SimpleNamespace(role="user", content=t["content"]) for t in turns]
        )
        assert p.language == c["language"], c["id"]
        assert p.script == turns[-1]["expected_script"], c["id"]


def test_negative_language_instruction_does_not_erase_positive_request():
    p = resolve_language(
        [SimpleNamespace(role="user", content="Reply in Hindi, not English.")]
    )
    assert p.language == "hi"


def test_policy_and_selector_remain_identical_across_variants():
    old = load_persona("baseline")
    for release in ["instructions", "examples"]:
        new = load_persona(release)
        assert new.policy_version == old.policy_version == "1.0.0"
        assert new.selector_version == old.selector_version == "1.0.0"
        assert new.safety_instruction == old.safety_instruction
