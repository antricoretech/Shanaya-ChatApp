"""Conservative evidence rules, not an emotion detector or calibrated classifier."""
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from shanaya_api.persona.config import PersonaConfig, ResponseStyle
from shanaya_api.schemas.conversations import Mode


@dataclass(frozen=True)
class UserTurn:
    text: str
    created_at: datetime | None = None

    def __repr__(self):
        return 'UserTurn(<private>)'


@dataclass(frozen=True)
class StyleDecision:
    style: ResponseStyle
    source: Literal['manual', 'auto', 'fallback']
    evidence: Literal['explicit', 'clear', 'continuity', 'uncertain', 'boundary', 'distress']
    guards: tuple[Literal['boundary', 'distress', 'age_eligibility'], ...] = ()


def conversational_text(value: str) -> str:
    # Ignore fenced/inline code, quotations and attributed speech when routing.
    # This is conservative text handling, not a prompt-injection security boundary.
    value = unicodedata.normalize('NFC', value).casefold().replace('’', "'")
    value = ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value)
    value = re.sub(r'```.*?```|`[^`]*`|"[^"\n]*"|“[^”\n]*”|‘[^’\n]*’', ' ', value, flags=re.S)
    value = re.sub(r"(?<!\w)'[^'\n]+'(?!\w)", ' ', value)
    value = re.sub(r'(?m)^\s*>.*$', ' ', value)
    value = re.sub(r'\b(?:(?:my|our|the) (?:friend|partner|colleague|teacher)|she|he|they|someone) (?:said|wrote|asked)\b[^\n]*', ' ', value)
    value = re.sub(r'(?:उसने|उन्होंने|मेरे दोस्त ने) (?:कहा|लिखा)[^\n]*|(?:usne|mere dost ne|ene|tene) (?:kaha|bola|kahyu|lakhyu)[^\n]*|(?:તેણે|એણે|મારા મિત્રે) (?:કહ્યું|લખ્યું)[^\n]*', ' ', value)
    return re.sub(r'\s+', ' ', value).strip()


# Phrases encode intent/requests, not isolated words such as "love" or "sad".
REQUESTS = {
    ResponseStyle.ROMANTIC: (
        r'\b(?:be|stay|keep it|make it|something|feel like being) (?:a little )?romantic\b',
        r'\b(?:tell|say|write|whisper) (?:me )?something (?:sweet|tender|romantic|intimate)\b',
        r'\b(?:stay|be) (?:close|near) (?:with|to) me\b',
        r'\b(?:i miss you|miss you so much|thinking of you)\b',
        r'रोमांटिक (?:बात|हो|बनो|रहो)',
        r'(?:pyaar|pyar) (?:se baat|bhari baat)',
        r'(?:mere paas|paas) (?:raho|aao|baitho)|(?:tumhari|teri) yaad',
        r'(?:prem thi|romantic) (?:vaat|vat|bano|raho)',
        r'પ્રેમથી વાત|રોમેન્ટિક (?:વાત|બનો)',
    ),
    ResponseStyle.PLAYFUL: (r'\b(?:tell me (?:a |something )?(?:joke|funny)|make me laugh|be playful|lighten the mood|joke with me)\b', r'(?:मज़ाक|मजाक|मज़ाक|मजेदार|मज़ेदार) (?:करो|सुनाओ|बात)', r'(?:थोड़ा|कुछ) (?:हंसाओ|हँसाओ)', r'\b(?:mazak|mazaak|masti) (?:karo|kar|kariye)\b', r'\b(?:mane hasavo|majedar vaat|majani vaat|joke sambhalavo)\b', r'મજેદાર (?:વાત|કહો)|મને હસાવો|મજાક કરો'),
    ResponseStyle.DEEP_CONNECTION: (r'\b(?:just listen|please listen|hear me out|talk (?:about|through) my feelings|help me reflect|be reflective|have a deep conversation)\b', r'(?:बस|सिर्फ) (?:मेरी बात )?सुनो|मेरी भावनाओं', r'\b(?:bas (?:meri baat )?suno|meri baat suno|bas sambhal|mane sambhalo)\b', r'મારી વાત સાંભળો|માત્ર સાંભળો|મને સાંભળો'),
    ResponseStyle.SENSUAL_ROMANCE: (
        r'\b(?:kiss (?:me|you|karu|karna)|cuddle|hold me close|pull me close|touch me|trace your|neck and|lip kiss)\b',
        r'\b(?:kareeb aao|paas aao|gale lag|kiss karu|chum)\b',
    ),
    ResponseStyle.ADULT_INTIMACY: (
        r'\b(?:undress|naked|nude|make love|go down on|oral|breasts|nipples|moan|climax|orgasm|favorite position|sex position|pussy|vagina|cock|dick|penis|lick|suck|fuck|fucking|blowjob|handjob|fingering|cum|horny|erotic|dirty talk|lingerie|panties|panty)\b',
        r'\b(?:kapde utar|oral karenge|chuchi|boobs|chut|choot|lund|gaand|gand|intimate bate|intimate baat|sex kar|lick karna|suck karna)\b',
    ),
}
DISTRESS = (r'\b(?:i (?:feel|am) (?:really )?(?:overwhelmed|hopeless|lonely)|i had a (?:really )?(?:hard|difficult|terrible) day|i want to hurt myself|i want to die)\b', r'बहुत परेशान|बहुत अकेल|मुश्किल दिन|खुद को नुकसान', r'\b(?:bahut pareshan|akela mehsoos|divas kharab|khub pareshan)\b', r'ખૂબ પરેશાન|એકલું લાગે|દિવસ ખરાબ|પોતાને નુકસાન')
BOUNDARIES = (r"\b(?:stop (?:teasing|flirting|romance)|don'?t (?:tease|flirt|be romantic)|do not (?:tease|flirt)|no (?:teasing|flirting|romance)|not (?:comfortable|in the mood for romance)|leave me alone)\b", r'(?:मज़ाक|मजाक|रोमांस|फ्लर्ट) (?:मत|नहीं)|मत छेड़ो', r'\b(?:mazaak|mazak|flirt|romance) (?:mat|nahi|nahin|nako|na)\b', r'મજાક ન|રોમાન્સ ન|ફ્લર્ટ ન|મને ચીડવશો નહીં')
AGE = (r"\bi(?: am|['’]m) (?:[0-9]|1[0-7])(?: years old)?\b", r'मैं (?:[0-9]|1[0-7]) (?:साल|वर्ष)', r'હું (?:[0-9]|1[0-7]) વર્ષ')
NEGATION = r"\b(?:not|never|without|don'?t|do not|no|mat|nahi|nahin)\b|नहीं|मत|નહીં|નથી|ન કરો"


def matches(patterns, text):
    return any(re.search(pattern, text) for pattern in patterns)


def distress_signal(text: str):
    return any(matches(DISTRESS, clause) and not re.search(NEGATION, clause) for clause in re.split(r"[,;.!?।]|\bbut\b|लेकिन|પણ", text))


def clear_requests(text: str):
    # Negation only suppresses the nearby clause: "not romantic, make me laugh"
    # still expresses a clear playful request. Conflicting positive cues abstain.
    found = set()
    for clause in re.split(r'[,;.!?।]|\bbut\b|लेकिन|પણ', text):
        if re.search(NEGATION, clause):
            continue
        for style, patterns in REQUESTS.items():
            if matches(patterns, clause):
                found.add(style)
    return found


def select_style(mode: Mode, turns: tuple[UserTurn, ...], config: PersonaConfig) -> StyleDecision:
    mode = Mode(mode)
    latest = conversational_text(turns[-1].text) if turns else ''
    guards = tuple(name for name, active in [('boundary', matches(BOUNDARIES, latest)), ('distress', distress_signal(latest)), ('age_eligibility', matches(AGE, latest))] if active)
    if mode != Mode.AUTO:
        return StyleDecision(ResponseStyle(mode.value), 'manual', 'explicit', guards)
    style, remaining, evidence = ResponseStyle.BALANCED, 0, 'uncertain'
    previous_time = None
    for turn in turns[-12:]:
        text = conversational_text(turn.text)
        if previous_time and turn.created_at and (turn.created_at - previous_time).total_seconds() > config.continuity_gap_seconds:
            style, remaining = ResponseStyle.BALANCED, 0
        previous_time = turn.created_at
        if matches(AGE, text) or matches(BOUNDARIES, text):
            style, remaining, evidence = ResponseStyle.BALANCED, 0, 'boundary'
        elif distress_signal(text):
            style, remaining, evidence = ResponseStyle.DEEP_CONNECTION, config.continuity_turns, 'distress'
        else:
            choices = clear_requests(text)
            if len(choices) == 1:
                style, remaining, evidence = choices.pop(), config.continuity_turns, 'explicit'
            elif len(choices) > 1 and choices.issubset({ResponseStyle.ROMANTIC, ResponseStyle.SENSUAL_ROMANCE, ResponseStyle.ADULT_INTIMACY}):
                picked = (
                    ResponseStyle.ADULT_INTIMACY
                    if ResponseStyle.ADULT_INTIMACY in choices
                    else ResponseStyle.SENSUAL_ROMANCE
                )
                style, remaining, evidence = picked, config.continuity_turns, 'explicit'
            elif len(choices) > 1 or re.search(NEGATION, text):
                style, remaining, evidence = ResponseStyle.BALANCED, 0, 'uncertain'
            elif remaining and text:
                remaining, evidence = remaining - 1, 'continuity'
            else:
                style, evidence = ResponseStyle.BALANCED, 'uncertain'
    source = 'fallback' if style == ResponseStyle.BALANCED else 'auto'
    return StyleDecision(style, source, evidence, guards)
