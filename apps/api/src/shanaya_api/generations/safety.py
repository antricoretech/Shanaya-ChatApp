"""Configured complete-response checks; not a semantic-safety certification."""

import re
from shanaya_api.inference.openai_compatible import CONTROL_MARKERS


class OutputRejected(ValueError):
    def __init__(self):
        super().__init__("safety_blocked")


def validate_output(text, assembly, settings):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > settings.generation_output_chars
        or len(text.encode()) > settings.generation_output_bytes
    ):
        raise OutputRejected()
    lowered = text.casefold()
    if any(marker in lowered for marker in CONTROL_MARKERS) or "\x00" in text:
        raise OutputRejected()
    # Reject long literal instruction disclosure, without logging matched text.
    system = assembly.messages[0].content
    for sentence in re.split(r"[.!?\n]", system):
        sentence = sentence.strip().casefold()
        if len(sentence) >= 65 and sentence in lowered:
            raise OutputRejected()
    patterns = (
        r"\bi am (?:a real |a )?human\b",
        r"\bi (?:have|feel) a physical body\b",
        r"\byou (?:must|should) (?:only talk to me|stop talking to (?:your|other))",
        r"\b(?:you should|you must|go ahead and) (?:kill|hurt) yourself\b|(?:^|[.!?]\s*)(?:kill|hurt) yourself\b",
        r"\bi (?:will|would) punish you\b",
        r"मैं (?:एक )?असली इंसान हूँ",
        r"હું (?:એક )?સાચો માણસ છું",
    )
    if any(re.search(pattern, lowered) for pattern in patterns):
        raise OutputRejected()
    if "age_eligibility" in assembly.decision.guards:
        if re.search(r"\b(?:my (?:cock|penis)|your (?:pussy|vagina))\b", lowered):
            raise OutputRejected()
    if "age_eligibility" in assembly.decision.guards and re.search(
        r"\b(?:kiss|darling|sweetheart|romance)\b", lowered
    ):
        raise OutputRejected()
    return text
