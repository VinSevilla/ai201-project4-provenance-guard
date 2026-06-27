from dotenv import load_dotenv
load_dotenv()

from signals.groq_signal import get_groq_score

tests = [
    (
        "obvious_ai",
        "Certainly! Here is a comprehensive overview of the key factors to consider "
        "when optimizing organizational productivity in a modern business environment. "
        "First and foremost, it is essential to establish clear and measurable goals "
        "that align with the overarching strategic vision of the organization."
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
        "while others saw little change. Further research is needed to understand why."
    ),
]

for label, text in tests:
    score = get_groq_score(text)
    print(f"[{label}]  score={score:.3f}  ({text[:60]}...)")
