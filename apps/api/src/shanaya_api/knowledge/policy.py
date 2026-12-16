"""Conservative low-cost retrieval decision; no extra model or prompt call."""

import re
import unicodedata

_CASUAL = {
    "hi", "hello", "hey", "hii", "good morning", "good night", "thanks",
    "thank you", "miss you", "i miss you", "love you", "good bot",
    "नमस्ते", "हाय", "शुभ रात्रि", "धन्यवाद", "याद आ रही हो", "प्यार",
    "નમસ્તે", "કેમ છો", "આભાર", "યાદ આવે છે", "પ્રેમ",
    "hi, કેમ છો?",
}
_NON_KNOWLEDGE_PERSONAL = re.compile(
    r"^(?:how are you(?: doing)?|what(?:'s| is) up|who are you|what is your name|"
    r"what do you think(?: of me)?|how do you feel|what makes you happy|"
    r"kya haal hai|kaise ho|kem cho|कैसे हो|तुम कैसी हो|કેમ છો)[.!? ]*$"
)
_FACTUAL = re.compile(
    r"\b(what|why|how|when|where|who|explain|tell me|describe|meaning|history|author|poem|poetry|poetic|literature|"
    r"culture|cultural|consent|boundary|boundaries|healthy relationship|source|fact|"
    r"kya|kyun|kaise|kab|kahan|kaun|batao|bataiye|samjhao|matlab|itihaas|kavita|sanskriti|"
    r"shu|kem|shaa mate|samjavo|arth|kavya)\b|"
    r"(क्या|क्यों|कैसे|कब|कहाँ|कौन|समझाओ|मतलब|इतिहास|कविता|संस्कृति|"
    r"શું|શા માટે|કેવી રીતે|ક્યારે|ક્યાં|કોણ|સમજાવો|અર્થ|કાવ્ય)"
)


def normalize_query(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold().strip()


def should_retrieve(value: str) -> bool:
    query = normalize_query(value)
    if not query or len(query) > 8000:
        return False
    if query in _CASUAL:
        return False
    if _NON_KNOWLEDGE_PERSONAL.fullmatch(query):
        return False
    return bool(_FACTUAL.search(query))
