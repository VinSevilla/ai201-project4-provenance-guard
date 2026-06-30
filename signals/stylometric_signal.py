import math
import re

_INFORMAL_MARKERS = {
    'ok', 'okay', 'so', 'like', 'honestly', 'lol', 'lmao', 'tbh', 'idk',
    'tbf', 'omg', 'gonna', 'wanna', 'kinda', 'sorta', 'dunno', 'yeah',
    'yep', 'nope', 'wow', 'ugh', 'hmm', 'nah', 'yikes',
}
_FIRST_PERSON = {'i', 'me', 'my', 'myself', 'mine'}


def _split_sentences(text: str) -> list:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]


def get_stylometric_score(text: str) -> float:
    """Return a 0–1 score of how AI-like the text's statistical properties are (1.0 = AI, 0.0 = human)."""
    sentences = _split_sentences(text)
    if len(sentences) < 1:
        return 0.5

    # H1: sentence length variance — AI text is uniformly structured (low CV → high AI score)
    if len(sentences) >= 2:
        lengths = [len(s.split()) for s in sentences]
        mean_len = sum(lengths) / len(lengths)
        std_len = math.sqrt(sum((l - mean_len) ** 2 for l in lengths) / len(lengths))
        cv_len = std_len / (mean_len + 1e-9)
        h1 = max(0.0, min(1.0, 1.0 - cv_len / 1.5))
    else:
        h1 = 0.5

    # H2: informal marker density — casual human writing uses contractions, first-person
    # pronouns, and informal vocabulary that AI-generated text avoids entirely.
    # High density → human-like → low AI score. Calibrated multiplier of 8 so that
    # ~12% informal density (typical casual text) maps near 0.
    words = re.findall(r'\b\w+\b', text.lower())
    contractions = len(re.findall(r"\b\w+'\w+\b", text.lower()))
    informal_count = sum(1 for w in words if w in _INFORMAL_MARKERS or w in _FIRST_PERSON)
    informal_density = (informal_count + contractions) / (len(words) + 1e-9)
    h2 = max(0.0, min(1.0, 1.0 - informal_density * 8))

    # H3: complex vocabulary ratio — AI text favors longer, polysyllabic academic words.
    # Calibrated range: ≤10% long words → 0.0 (human), ≥35% long words → 1.0 (AI).
    prop_long = sum(1 for w in words if len(w) >= 7) / (len(words) + 1e-9)
    h3 = max(0.0, min(1.0, (prop_long - 0.10) / 0.25))

    return round((h1 + h2 + h3) / 3, 4)
