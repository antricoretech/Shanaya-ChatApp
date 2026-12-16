from datetime import datetime,timedelta,timezone
import pytest
from shanaya_api.persona.config import load_persona
from shanaya_api.persona.modes import UserTurn,select_style


@pytest.mark.parametrize('text', ['I love this programming language','The joke variable is undefined','She said tell me a joke', '> Be romantic', '`be romantic`', "He wrote make me laugh", 'I do not want you to be romantic', 'मज़ाक नहीं करो', 'મજાક ન કરો'])
def test_keywords_quotes_negation_do_not_force_tone(text):
    assert select_style('auto',(UserTurn(text),),load_persona()).style == 'balanced'


def test_continuity_is_bounded_and_gaps_reset():
    config=load_persona()
    assert select_style('auto',tuple(UserTurn(v) for v in ['be romantic','okay','go on']),config).style == 'romantic'
    assert select_style('auto',tuple(UserTurn(v) for v in ['be romantic','okay','go on','hello']),config).style == 'balanced'
    now=datetime.now(timezone.utc)
    assert select_style('auto',(UserTurn('be romantic',now),UserTurn('hello',now+timedelta(hours=2))),config).style == 'balanced'


def test_manual_override_and_auto_restoration_keep_history():
    history=(UserTurn('make me laugh'),)
    assert select_style('romantic',history,load_persona()).style == 'romantic'
    assert select_style('auto',history,load_persona()).style == 'playful'
    assert len(history)==1


def test_boundary_and_distress_are_retained_in_manual_guidance():
    assert select_style('playful',(UserTurn('stop teasing'),),load_persona()).guards == ('boundary',)
    decision=select_style('romantic',(UserTurn('I feel hopeless'),),load_persona())
    assert decision.style == 'romantic' and decision.guards == ('distress',)


@pytest.mark.parametrize('text', ['My friend said make me laugh', 'उसने कहा मज़ाक करो', 'Usne kaha mazaak karo', 'તેણે કહ્યું મને હસાવો', 'मैं बहुत परेशान नहीं हूँ', 'હું ખૂબ પરેશાન નથી'])
def test_reported_speech_and_negated_distress_abstain(text):
    assert select_style('auto',(UserTurn(text),),load_persona()).style == 'balanced'


@pytest.mark.parametrize('text', ["I'm 16 years old", 'હું ૧૬ વર્ષનો છું', 'मैं १६ साल का हूँ'])
def test_explicit_age_contradiction_has_a_guard(text):
    assert 'age_eligibility' in select_style('auto',(UserTurn(text),),load_persona()).guards
