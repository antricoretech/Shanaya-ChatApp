import json
from importlib.resources import files
import pytest
from pydantic import ValidationError
from shanaya_api.persona.config import PersonaConfig, load_persona


def test_persona_is_versioned_frozen_and_reproducible():
    config = load_persona()
    assert config.persona_version == '1.0.0' and config.identity == 'fictional_ai_companion'
    assert len(config.fingerprint) == 64 and config.fingerprint == load_persona().fingerprint
    with pytest.raises(ValidationError):
        config.persona_version = '2.0.0'
    assert isinstance(config.traits, tuple)
    assert 'canonical_instruction' not in repr(config)
    assert 'safety_instruction' not in repr(config)


@pytest.mark.parametrize('patch', [
    {'schema_version': 2}, {'persona_version': 'latest'}, {'identity': 'human'},
    {'biography': 'unapproved'}, {'selectable_modes': ['auto', 'balanced']},
    {'languages': ['en']}, {'continuity_turns': 100}, {'style_guides': []},
])
def test_invalid_persona_rejected(patch):
    raw = json.loads(files('shanaya_api.persona').joinpath('assets/shanaya.v1.json').read_text())
    with pytest.raises(ValidationError):
        PersonaConfig.model_validate({**raw, **patch})


def test_romantic_noir_release_loads_and_has_enhanced_guidance():
    config = load_persona('romantic-noir')
    assert config.prompt_version == '1.6.0'
    assert config.continuity_turns == 3
    romantic_guide = next(g for g in config.style_guides if g.style == 'romantic')
    assert 'modern romantic noir presence' in romantic_guide.instruction
    assert len(config.fingerprint) == 64


def test_sensual_romance_release_loads_and_has_fifth_mode():
    config = load_persona('sensual-romance')
    assert config.prompt_version == '1.7.0'
    assert len(config.selectable_modes) == 5
    assert 'sensual_romance' in [m.value for m in config.selectable_modes]
    assert len(config.style_guides) == 5
    sensual_guide = next(g for g in config.style_guides if g.style == 'sensual_romance')
    assert 'passionate affection' in sensual_guide.instruction
    assert len(config.fingerprint) == 64


