"""Bounded preference evidence, not ethnicity detection or durable memory.
Only validated identifiers leave this resolver; quoted/private text never does.
"""

from enum import StrEnum
from typing import Literal
import re
from shanaya_api.persona.config import ImmutableModel
from shanaya_api.persona.modes import conversational_text


class Language(StrEnum):
    ENGLISH = "en"
    HINDI = "hi"
    HINGLISH = "hinglish"
    GUJARATI = "gu"
    MARATHI = "mr"
    PUNJABI = "pa"
    BENGALI = "bn"
    TAMIL = "ta"
    TELUGU = "te"
    URDU = "ur"
    SPANISH = "es"
    FRENCH = "fr"
    GERMAN = "de"
    PORTUGUESE = "pt"
    ARABIC = "ar"
    UNCERTAIN = "und"


class Script(StrEnum):
    LATIN = "latin"
    DEVANAGARI = "devanagari"
    GUJARATI = "gujarati"
    GURMUKHI = "gurmukhi"
    BENGALI = "bengali"
    TAMIL = "tamil"
    TELUGU = "telugu"
    ARABIC = "arabic"
    CONTEXTUAL = "contextual"


class LanguagePreference(ImmutableModel):
    language: Language = Language.UNCERTAIN
    script: Script = Script.CONTEXTUAL
    address: Literal["respectful", "familiar"] = "respectful"
    source: Literal["explicit", "inferred", "context", "uncertain"] = "uncertain"


NAMES = {
    "english": "en",
    "अंग्रेज़ी": "en",
    "अंग्रेजी": "en",
    "અંગ્રેજી": "en",
    "hindi": "hi",
    "हिंदी": "hi",
    "हिन्दी": "hi",
    "હિન્દી": "hi",
    "હિંદી": "hi",
    "hinglish": "hinglish",
    "हिंग्लिश": "hinglish",
    "હિંગ્લિશ": "hinglish",
    "gujarati": "gu",
    "गुजराती": "gu",
    "ગુજરાતી": "gu",
    "marathi": "mr",
    "मराठी": "mr",
    "punjabi": "pa",
    "ਪੰਜਾਬੀ": "pa",
    "पंजाबी": "pa",
    "bengali": "bn",
    "bangla": "bn",
    "বাংলা": "bn",
    "tamil": "ta",
    "தமிழ்": "ta",
    "telugu": "te",
    "తెలుగు": "te",
    "urdu": "ur",
    "اردو": "ur",
    "spanish": "es",
    "español": "es",
    "espanol": "es",
    "french": "fr",
    "français": "fr",
    "francais": "fr",
    "german": "de",
    "deutsch": "de",
    "portuguese": "pt",
    "português": "pt",
    "portugues": "pt",
    "arabic": "ar",
    "العربية": "ar",
}
NAME = "(?:" + "|".join(NAMES) + ")"
DEFAULT_SCRIPT = {
    "en": Script.LATIN,
    "hi": Script.DEVANAGARI,
    "hinglish": Script.LATIN,
    "gu": Script.GUJARATI,
    "mr": Script.DEVANAGARI,
    "pa": Script.GURMUKHI,
    "bn": Script.BENGALI,
    "ta": Script.TAMIL,
    "te": Script.TELUGU,
    "ur": Script.ARABIC,
    "es": Script.LATIN,
    "fr": Script.LATIN,
    "de": Script.LATIN,
    "pt": Script.LATIN,
    "ar": Script.ARABIC,
    "und": Script.CONTEXTUAL,
}
ACK = re.compile(
    r"^(?:ok(?:ay)?|yes|no|(?:please )?continue|go on|tell me more|aage bolo|aagal kaho|आगे बताओ|આગળ કહો|thanks?|thank you|hmm?|ha[an]?|ji|theek(?: hai)?|thik(?: che| hai)?|saru|barabar|ठीक(?: है)?|हाँ|जी|બરાબર|સારું|હા)[.!।\s]*$"
)


def preference_text(value):
    value = conversational_text(value[:8000])
    # Introductory example blocks cannot set preferences, even unquoted.
    value = re.sub(
        r"(?:\b(?:example|e\.g\.|udaharan)\b|उदाहरण|માત્ર ઉદાહરણ|ઉદાહરણ)[^:：]{0,90}[:：].*$",
        " ",
        value,
    )
    return value


def explicit_language(text, *, revision='1.0.0'):
    choices = []
    for clause in re.split(r"[,.!?;।]|\b(?:but|and)\b|लेकिन|और|અને|પણ", text):
        if re.search(
            r"\b(?:don't|do not|not|never|nahi|nahin)\b|नहीं|मत |નહીં|ન કરો", clause
        ):
            continue
        if revision=='1.1.0':
            # Demonstrated defect: short directed corrections after an explicit
            # preference were ignored. Match whole clauses, never mere mentions.
            short=re.fullmatch(
                rf'(?:(?:please|now|actually|instead|अब|હવે)\s+)?({NAME})(?:\s+(?:please|कृपया|કૃપા કરીને|બોલો|બોલજો|बोलिए|बोलो))?',
                clause.strip())
            if short and clause.strip()!=short.group(1):
                choices.append(NAMES[short.group(1)])
        for match in re.finditer(NAME, clause, re.IGNORECASE):
            before = clause[max(0, match.start() - 65) : match.start()]
            after = clause[match.end() : match.end() + 45]
            if re.search(
                r"\b(?:in|to|use|keep|speak|write|reply|respond|talk|answer|continue|romanized)\b[^,;]{0,45}$",
                before,
                re.IGNORECASE,
            ) or re.match(
                r"\s*(?:में|मे\b|માં|mein\b|me\b|ma\b|maa\b|roman\b|devanagari\b|script\b|lipi\b|hi\b)",
                after,
                re.IGNORECASE,
            ):
                choices.append(NAMES[match.group().lower()])
    return choices[-1] if choices else None


def positive_clauses(text):
    for clause in re.split(r"[,;.!?।]|\b(?:but|and)\b|लेकिन|और|અને|પણ", text):
        if not re.search(
            r"\b(?:don't|do not|not|never|nahi|nahin)\b|नहीं|मत |નહીં|ન કરો", clause
        ):
            yield clause


def explicit_script(text):
    selected = None
    for clause in positive_clauses(text):
        requested = explicit_language(clause) or re.search(
            r"\b(?:reply|write|speak|keep|use|switch|continue|rakho|rakhiye|rakhen|rakhna|rakho|aapo)\b|लिपि.*(?:रख|लिख)|લિપિ.*(?:રાખ|લખ)",
            clause,
        )
        if not requested:
            continue
        if re.search(r"\b(?:roman(?:ized)?|latin)\b|रोमन|રોમન", clause, re.IGNORECASE):
            selected = Script.LATIN
        elif re.search(r"\bdevanagari\b|देवनागरी", clause, re.IGNORECASE):
            selected = Script.DEVANAGARI
        elif re.search(r"ગુજરાતી લિપિ|gujarati script", clause, re.IGNORECASE):
            selected = Script.GUJARATI
    return selected


def explicit_address(text, current):
    selected = current
    for clause in positive_clauses(text):
        if re.search(
            r"(?:\b(?:mujhe|mane|call me|address me)\b|मुझे|મને).{0,35}(?:\b(?:tum|tu)\b|तुम|તું)",
            clause,
        ):
            selected = "familiar"
        elif re.search(
            r"(?:\b(?:mujhe|mane|call me|address me)\b|मुझे|મને).{0,35}(?:\b(?:aap|tame)\b|आप|તમે)",
            clause,
        ):
            selected = "respectful"
    return selected


def infer(text):
    if ACK.fullmatch(text) or len(text.strip()) < 4:
        return None
    gu = sum("\u0a80" <= c <= "\u0aff" for c in text)
    deva = sum("\u0900" <= c <= "\u097f" for c in text)
    pa = sum("\u0a00" <= c <= "\u0a7f" for c in text)
    bn = sum("\u0980" <= c <= "\u09ff" for c in text)
    ta = sum("\u0b80" <= c <= "\u0bff" for c in text)
    te = sum("\u0c00" <= c <= "\u0c7f" for c in text)
    ar = sum("\u0600" <= c <= "\u06ff" for c in text)
    if gu >= 4 and gu > deva:
        return Language.GUJARATI
    if pa >= 4:
        return Language.PUNJABI
    if bn >= 4:
        return Language.BENGALI
    if ta >= 4:
        return Language.TAMIL
    if te >= 4:
        return Language.TELUGU
    if ar >= 4:
        if any(c in text for c in ("ے", "ں", "ہ", "ک", "گ", "ٹ", "ڈ", "ڑ")):
            return Language.URDU
        return Language.ARABIC
    if deva >= 4 and deva > gu:
        if re.search(r"(?:आहे|नाही|तुम्ही|मला|काय|करतो|करते|माझं|माझा)", text):
            return Language.MARATHI
        return Language.HINDI
    # Sparse Romanization stays uncertain. Require multiple distinctive cues.
    gu_cues = sum(
        bool(re.search(p, text, re.IGNORECASE))
        for p in [
            r"\b(?:hu|ame|tame|tamne|mane|maru|tamaru|aapnu)\b",
            r"\b(?:chhe|che|chho|cho|chhu|nathi|thaay|thay|hatu|hata|hati)\b",
            r"\b(?:shu|kem|kyare|kyaarek|kevi|kevo|kevu)\b",
            r"\b(?:jyare|tyare|vachhe|vagar|mate|maate|aagal|saathe|sthiti)\b",
            r"\b(?:saachi|saachu|vaat|karvi|karva|karjo|jaalvvo|matbhed|game|gamu|gamy)\b",
        ]
    )
    hi_cues = sum(
        bool(re.search(p, text, re.IGNORECASE))
        for p in [
            r"\b(?:mujhe|mujhse|mujhko|tumhe|tumko|tumhara|tumhari|tumhare|aapko|apko|aapke|apke|aapki|apki|aap|meri|mera|mere|tera|teri|tere|tum|main|apna|apni|apne|hum|hume|hame|humko|tujhe|tujhko|yahan|wahan|waha|yaha|jitna|kitna|utna)\b",
            r"\b(?:hai|hain|hoon|hun|raha|rahi|rahe|hua|hui|huye|sakta|sakti|sakte|chahta|chahti|chahte)\b",
            r"\b(?:kya|kaise|kaisi|kese|kesa|kesi|kaisa|kahan|kyu|kyun|kyuki|kab|bahut|bohot|pasand|abhi|aaj|kal|toh|bilkul|zaroor|zarur|kuch|nahi|haan|acha|accha|theek|thoda|zyada|aur|bhi|sirf|bas|mein|tak|mast|maza|mazza)\b",
            r"\b(?:karna|karo|kare|karein|karen|karenge|karungi|karunga|karti|karta|jana|jaana|aana|dena|lena|batao|btao|bata|dikhao|bhejo|chahiye|bolna|bolo|chalo|dekho|milna|milo|lagta|lagti|pyaar|yaar|jaan)\b",
        ]
    )
    if hi_cues >= 1 and re.search(r"\b(?:he|ho|tha|thi|na|me|se|ko|ka|ki|ke|pe|par|woh|wo|ye|yeh)\b", text, re.IGNORECASE):
        hi_cues += 1
    if gu_cues >= 2 and not hi_cues:
        return Language.GUJARATI
    if hi_cues >= 2 and not gu_cues:
        return Language.HINDI
    if re.search(
        r"\b(?:please|would|could|what|how|hello|thanks|today|yesterday)\b", text, re.IGNORECASE
    ) and not (gu_cues or hi_cues):
        return Language.ENGLISH
    if sum(bool(re.search(p, text, re.I)) for p in (r"\b(?:hola|como|estas|buenos|gracias|quiero|contigo|noche)\b", r"[¿¡ñ]")) >= 2:
        return Language.SPANISH
    if sum(bool(re.search(p, text, re.I)) for p in (r"\b(?:bonjour|salut|merci|comment|je\s+suis|avec\s+toi|soir|ça)\b", r"[éèêàç]")) >= 2:
        return Language.FRENCH
    if sum(bool(re.search(p, text, re.I)) for p in (r"\b(?:hallo|danke|wie\s+geht|ich\s+bin|mit\s+dir|nacht|schön)\b", r"[äöüß]")) >= 2:
        return Language.GERMAN
    if sum(bool(re.search(p, text, re.I)) for p in (r"\b(?:olá|ola|obrigado|obrigada|tudo\s+bem|você|comigo|noite)\b", r"[ãõç]")) >= 2:
        return Language.PORTUGUESE
    return None


def resolve_language(messages, *, limit=40, revision='1.0.0'):
    if not 1 <= limit <= 100:
        raise ValueError("Bounded language history required")
    if revision not in {'1.0.0','1.1.0'}:
        raise ValueError('Unknown language resolver revision')
    result = LanguagePreference()
    sticky_language = False
    sticky_script = False
    for message in tuple(messages)[-limit:]:
        if message.role != "user":
            continue
        text = preference_text(message.content)
        if not text or ACK.fullmatch(text):
            continue
        language = explicit_language(text,revision=revision)
        script = explicit_script(text)
        address = explicit_address(text, result.address)
        if language:
            sticky_language = True
            selected = Language(language)
            native_script = (
                Script.GUJARATI
                if selected == Language.GUJARATI and any("\u0a80" <= c <= "\u0aff" for c in text)
                else Script.DEVANAGARI
                if selected in (Language.HINDI, Language.MARATHI) and any("\u0900" <= c <= "\u097f" for c in text)
                else Script.GURMUKHI
                if selected == Language.PUNJABI and any("\u0a00" <= c <= "\u0a7f" for c in text)
                else Script.BENGALI
                if selected == Language.BENGALI and any("\u0980" <= c <= "\u09ff" for c in text)
                else Script.TAMIL
                if selected == Language.TAMIL and any("\u0b80" <= c <= "\u0bff" for c in text)
                else Script.TELUGU
                if selected == Language.TELUGU and any("\u0c00" <= c <= "\u0c7f" for c in text)
                else Script.ARABIC
                if selected in (Language.URDU, Language.ARABIC) and any("\u0600" <= c <= "\u06ff" for c in text)
                else None
            )
            if script:
                sticky_script = True
            elif native_script:
                script = native_script
                sticky_script = False
            elif not sticky_script or (result.language and selected != result.language):
                script = DEFAULT_SCRIPT[selected]
                sticky_script = False
            result = LanguagePreference(
                language=selected,
                script=script or result.script,
                address=address,
                source="explicit",
            )
        elif script:
            sticky_script = True
            result = result.model_copy(
                update={"script": script, "address": address, "source": "explicit"}
            )
        elif not sticky_language and (selected := infer(text)):
            # Inferred Roman language does not imply a switch to native script.
            native = (
                Script.GUJARATI
                if selected == Language.GUJARATI
                and any("\u0a80" <= c <= "\u0aff" for c in text)
                else Script.DEVANAGARI
                if selected in (Language.HINDI, Language.MARATHI)
                and any("\u0900" <= c <= "\u097f" for c in text)
                else Script.GURMUKHI
                if selected == Language.PUNJABI and any("\u0a00" <= c <= "\u0a7f" for c in text)
                else Script.BENGALI
                if selected == Language.BENGALI and any("\u0980" <= c <= "\u09ff" for c in text)
                else Script.TAMIL
                if selected == Language.TAMIL and any("\u0b80" <= c <= "\u0bff" for c in text)
                else Script.TELUGU
                if selected == Language.TELUGU and any("\u0c00" <= c <= "\u0c7f" for c in text)
                else Script.ARABIC
                if selected in (Language.URDU, Language.ARABIC) and any("\u0600" <= c <= "\u06ff" for c in text)
                else Script.LATIN
            )
            result = LanguagePreference(
                language=selected,
                script=result.script if sticky_script else native,
                address=address,
                source="inferred",
            )
        else:
            result = result.model_copy(update={"address": address})
    return result
