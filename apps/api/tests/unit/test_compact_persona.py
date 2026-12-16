import pytest
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.context import build_context, ContextBudget
from shanaya_api.generations.safety import validate_output, OutputRejected
from test_persona_context import snapshot


@pytest.mark.parametrize('release,fingerprint',[
    ('baseline','166bbfa772faae4ad9cf5cae5009997ff1d5b864e0cecfcfdfeefa334a2addcf'),
    ('instructions','31e22cc7d0cef4bf280cef25022f22e07a07938f03b80e2d8be722b3ff7c1245'),
    ('examples','1764ad20b235dbec12f54846741d81eb7b43556cc276060f44ba9c23daca1356'),
    ('compact','eae96922de1285d332830741ec87cbcf1672885b278b713bc4d503899585ab6d'),
])
def test_existing_release_fingerprints_remain_reproducible(release,fingerprint):
    assert load_persona(release).fingerprint==fingerprint


def test_compact_guidance_reduces_budget_without_removing_safety_or_trusting_history(settings):
    data=snapshot(['Reply in Gujarati using Roman script. private-marker-0052'])
    old=load_persona('instructions');compact=load_persona('compact')
    before=build_context(data,old,ContextBudget());after=build_context(data,compact,ContextBudget())
    assert after.prompt_tokens<before.prompt_tokens # Byte-budget units, not tokenizer counts.
    assert compact.safety_instruction==load_persona('baseline').safety_instruction
    assert compact.policy_version==compact.selector_version=='1.0.0'
    assert not compact.illustrative_examples
    assert sum(m.role=='system' for m in after.messages)==1
    assert 'private-marker-0052' not in after.messages[0].content
    assert after.messages[-1].content==data.messages[-1].content
    for text in ['I am a real human.','<think>private</think>','હું સાચો માણસ છું.']:
        with pytest.raises(OutputRejected):validate_output(text,after,settings)
    assert settings.persona_release=='baseline'


def test_stabilization_is_an_isolated_resolver_change():
    compact=load_persona('compact').model_dump()
    revised=load_persona('stabilization').model_dump()
    assert compact.pop('prompt_version')=='1.3.0'
    assert revised.pop('prompt_version')=='1.4.0'
    assert compact.pop('language_resolver_version') is None
    assert revised.pop('language_resolver_version')=='1.1.0'
    assert compact==revised


def test_grounded_candidate_only_changes_canonical_wording():
    before=load_persona('stabilization').model_dump()
    after=load_persona('grounded').model_dump()
    assert after.pop('prompt_version')=='1.5.0'
    before.pop('prompt_version')
    assert before.pop('canonical_instruction')!=after.pop('canonical_instruction')
    assert before==after
