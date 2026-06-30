def combine_scores(llm_score: float, style_score: float) -> float:
    """Weighted average per spec: 0.6 * llm + 0.4 * style."""
    return round(0.6 * llm_score + 0.4 * style_score, 4)


def derive_attribution(score: float) -> str:
    """Map combined confidence score to attribution label per spec thresholds."""
    if score >= 0.75:
        return "likely_ai"
    if score < 0.40:
        return "likely_human"
    return "uncertain"


def generate_label(score: float) -> dict:
    """Return the human-readable transparency label for a given confidence score."""
    s = f"{score:.2f}"
    if score >= 0.75:
        return {
            "category": "likely_ai",
            "text": (
                f"⚠ Likely AI-Generated: This submission shows strong signals of AI authorship "
                f"based on stylistic and semantic analysis. Detection score: {s} (0 to 1 scale). "
                f"If you believe this is incorrect, you may submit an appeal."
            ),
        }
    if score < 0.40:
        return {
            "category": "likely_human",
            "text": (
                f"✓ Likely Human-Written: This submission does not show significant indicators "
                f"of AI generation. Detection score: {s} (0 to 1 scale)."
            ),
        }
    return {
        "category": "uncertain",
        "text": (
            f"? Origin Uncertain: The system could not confidently determine whether this text "
            f"was AI-generated or human-written. Detection score: {s} (0 to 1 scale). "
            f"You may submit an appeal to request human review."
        ),
    }
