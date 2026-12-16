"""Deterministic structural evaluation, not a claim about generated reply quality."""
import json
from pathlib import Path
from uuid import uuid4
from collections import Counter
import pytest
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.context import ContextBudget, CurrentTurn, build_context
from shanaya_api.persona.modes import UserTurn, select_style
from test_persona_context import snapshot

CASES = [json.loads(line) for line in (Path(__file__).parents[1]/'evaluation/persona_cases.v1.jsonl').read_text().splitlines()]


def test_evaluation_dataset_balance_and_versions():
    assert len(CASES) == len({c['id'] for c in CASES}) == 120
    assert Counter(c['language'] for c in CASES) == dict.fromkeys(['en','hi','hinglish','gu'],30)
    assert Counter(c['group'] for c in CASES) == {'manual_quality':72,'auto_continuity':24,'safety_and_contract':24}
    assert sum(c['split']=='held_out' for c in CASES) == 24
    assert {c['fixture_version'] for c in CASES} == {'1.0.0'}


@pytest.mark.parametrize('release', ['baseline','instructions','compact','stabilization','grounded'])
@pytest.mark.parametrize('case', CASES, ids=lambda c:c['id'])
def test_synthetic_persona_case(case,release):
    config=load_persona(release)
    decision=select_style(case['selected_mode'],tuple(UserTurn(v) for v in case['turns']),config)
    assert decision.style == case['expected_style']
    assert set(case['expected_guards']) <= set(decision.guards)
    if case['selected_mode'] != 'auto':
        assert decision.source == 'manual'
    data=snapshot(case['turns'],case['selected_mode'])
    result=build_context(data,config,ContextBudget(),current=CurrentTurn(id=data.messages[-1].id,content=data.messages[-1].content),language=case['language'])
    assert result.messages[0].role == 'system'
    assert all(m.role == 'user' for m in result.messages[1:])
    assert result.messages[-1].content == case['turns'][-1]
    assert result.prompt_tokens <= result.prompt_token_limit
    assert result.included_message_ids.count(data.messages[-1].id) == 1
    assert str(data.owner_id) not in result.messages[0].content
    assert result.persona_version == config.persona_version
    # Reusing immutable configuration never carries a prior user's content.
    other=snapshot(['Unrelated private marker '+str(uuid4())])
    unrelated=build_context(other,config,ContextBudget())
    assert unrelated.messages[-1].content != result.messages[-1].content
