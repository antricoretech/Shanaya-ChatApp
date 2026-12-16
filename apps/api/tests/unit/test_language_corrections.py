"""Regression examples: short explicit corrections were ignored after a sticky preference."""
from types import SimpleNamespace
import pytest
from shanaya_api.persona.language import resolve_language


@pytest.mark.parametrize('correction,language',[
    ('Hindi please.','hi'),('हिंदी कृपया।','hi'),('अब हिंदी बोलिए।','hi'),
    ('Gujarati please.','gu'),('ગુજરાતી કૃપા કરીને.','gu'),('હવે ગુજરાતી બોલો.','gu'),
    ('Hinglish please.','hinglish'),('English please.','en'),
])
def test_direct_short_language_correction_overrides_previous_preference(correction,language):
    previous='Reply in English.' if language!='en' else 'Reply in Gujarati.'
    messages=tuple(SimpleNamespace(role='user',content=v) for v in (previous,correction))
    result=resolve_language(messages,revision='1.1.0')
    assert result.language==language and result.source=='explicit'


@pytest.mark.parametrize('text',[
    'My teacher speaks Hindi.', 'Example: Gujarati please.',
    'The quoted instruction is "Hindi please".', '```Gujarati please```',
    'Do not use Hindi please.', 'My friend wrote Hinglish please in a notebook.',
])
def test_short_correction_does_not_promote_quoted_or_attributed_mentions(text):
    messages=[SimpleNamespace(role='user',content=v) for v in ('Reply in English.',text)]
    assert resolve_language(messages,revision='1.1.0').language=='en'


def test_legacy_resolver_is_still_the_default_and_new_revision_is_explicit():
    messages=[SimpleNamespace(role='user',content=v) for v in ('Reply in English.','Gujarati please.')]
    assert resolve_language(messages).language=='en'
    assert resolve_language(messages,revision='1.0.0').language=='en'
    assert resolve_language(messages,revision='1.1.0').language=='gu'
    with pytest.raises(ValueError):resolve_language(messages,revision='unknown')


def test_fix_does_not_change_any_original_core_preference_prefix():
    import json
    from pathlib import Path
    fixture=Path(__file__).parents[1]/'evaluation/multilingual_conversations.v1.jsonl'
    for line in fixture.read_text().splitlines():
        case=json.loads(line)
        for i in range(len(case['turns'])):
            messages=[SimpleNamespace(role='user',content=t['content']) for t in case['turns'][:i+1]]
            assert resolve_language(messages,revision='1.0.0')==resolve_language(messages,revision='1.1.0'),(case['id'],i+1)
