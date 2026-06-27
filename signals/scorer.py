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
