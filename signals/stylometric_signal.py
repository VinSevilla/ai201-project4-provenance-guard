import math
import re


def _split_sentences(text: str) -> list:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]


def get_stylometric_score(text: str) -> float:
    """Return a 0–1 score of how AI-like the text's statistical properties are (1.0 = AI, 0.0 = human)."""
    sentences = _split_sentences(text)
    if len(sentences) < 2:
        return 0.5  # not enough structure to measure

    # H1: sentence length variance — AI text is uniformly structured (low CV → high AI score)
    lengths = [len(s.split()) for s in sentences]
    mean_len = sum(lengths) / len(lengths)
    std_len = math.sqrt(sum((l - mean_len) ** 2 for l in lengths) / len(lengths))
    cv_len = std_len / (mean_len + 1e-9)
    h1 = max(0.0, min(1.0, 1.0 - cv_len / 1.5))

    # H2: type-token ratio — AI reuses common vocab (low TTR → high AI score)
    # Calibrated range: ttr<=0.4 → 1.0 (very repetitive), ttr>=0.8 → 0.0 (very diverse)
    words = re.findall(r'\b\w+\b', text.lower())
    ttr = len(set(words)) / (len(words) + 1e-9)
    h2 = max(0.0, min(1.0, (0.8 - ttr) / 0.4))

    # H3: punctuation consistency — AI punctuation is uniform across sentences (low CV → high AI score)
    punct_counts = [len(re.findall(r'[^\w\s]', s)) for s in sentences]
    mean_punct = sum(punct_counts) / len(punct_counts)
    if mean_punct < 0.5:
        h3 = 0.5  # too little punctuation to measure consistency
    else:
        std_punct = math.sqrt(sum((p - mean_punct) ** 2 for p in punct_counts) / len(punct_counts))
        cv_punct = std_punct / (mean_punct + 1e-9)
        h3 = max(0.0, min(1.0, 1.0 - cv_punct / 1.5))

    return round((h1 + h2 + h3) / 3, 4)
