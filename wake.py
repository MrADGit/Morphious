"""The wake word: "Hey Morphious". In its own file so it can be tested without Windows or a microphone."""
import re

# Written "Morphious", said "Morpheus".
PHRASE = "Hey Morphious"


def say_as(text: str) -> str:
    """The text handed to the speech engine, so it pronounces the name the way it should sound."""
    return re.sub(r"\bmorphious\b", "Morpheus", text, flags=re.IGNORECASE)

# An invented name gets spelled many ways by speech recognition: Morpheus, Morfeus, Morphius, "more fious"...
_FULL = r"(?:mor(?:e[\s-]?)?(?:ph|f)(?:ee|ia|io|e|i|y)?[\s-]?(?:ou|o|u)?s)"
# the full name, or the nickname "Morph" (the recognizer sometimes drops the "ph": "Mor")
_NAME = r"(?:" + _FULL + r"|mor(?:ph|ff?)?)"

WAKE = re.compile(r"\b(?:hey|hi|hay|heh|okay|ok)[\s,.!-]*" + _NAME + r"\b[\s,.!?-]*", re.IGNORECASE)

# The recognizer sometimes mishears the "Hey" ("Tick Morpheus", "8 Morpheus"): one short word + the name, at the
# very start. Only used to confirm a wake word the fast spotter already heard.
NEAR_WAKE_RE = re.compile(r"^\W*(?:[\w']{1,7}[\s,.!-]+)?" + _NAME + r"\b[\s,.!?-]*", re.IGNORECASE)


def written_as(heard: str) -> str:
    """The recognizer writes the name how it sounds; show it the way it is spelled."""
    heard = WAKE.sub(lambda m: re.sub(_FULL, "Morphious", m.group(0), flags=re.IGNORECASE), heard)
    return re.sub(r"\bmorpheus\b", "Morphious", heard, flags=re.IGNORECASE)
