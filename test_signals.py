from dotenv import load_dotenv
load_dotenv()

from signals.groq_signal import get_groq_score
from signals.stylometric_signal import get_stylometric_score
from signals.scorer import combine_scores, derive_attribution

tests = [
    (
        "obvious_ai",
        "Certainly! Here is a comprehensive overview of the key factors to consider "
        "when optimizing organizational productivity in a modern business environment. "
        "First and foremost, it is essential to establish clear and measurable goals "
        "that align with the overarching strategic vision of the organization. "
        "Additionally, fostering a culture of continuous improvement and open communication "
        "can significantly enhance overall team performance and efficiency."
    ),
    (
        "obvious_human",
        "ok so i was trying to fix my bike yesterday and completely stripped the bolt lol. "
        "spent like an hour on it and then my neighbor just walked over and did it in 2 min. "
        "embarrassing but also kinda funny idk"
    ),
    (
        "ambiguous",
        "The experiment showed mixed results. Some participants improved significantly "
        "while others saw little change. Further research is needed to understand why "
        "certain variables had such an outsized effect on the outcome."
    ),
]

print(f"{'input':<16} {'llm':>6} {'style':>6} {'combined':>9} {'attribution'}")
print("-" * 55)

for label, text in tests:
    llm = get_groq_score(text)
    style = get_stylometric_score(text)
    combined = combine_scores(llm, style)
    attribution = derive_attribution(combined)
    print(f"{label:<16} {llm:>6.3f} {style:>6.3f} {combined:>9.4f}  {attribution}")

print()
print("--- Threshold boundary checks (no Groq call) ---")
cases = [
    (0.75, "should be likely_ai"),
    (0.74, "should be uncertain"),
    (0.40, "should be uncertain"),
    (0.39, "should be likely_human"),
    (0.00, "should be likely_human"),
    (1.00, "should be likely_ai"),
]
for score, note in cases:
    result = derive_attribution(score)
    ok = (
        (score >= 0.75 and result == "likely_ai") or
        (0.40 <= score < 0.75 and result == "uncertain") or
        (score < 0.40 and result == "likely_human")
    )
    status = "OK" if ok else "FAIL"
    print(f"  score={score:.2f} → {result:<15} {note}  [{status}]")
