import os
import re

from groq import Groq

_client = None

_SYSTEM_PROMPT = """\
You are an expert AI-generated text detector. Your job is to assign a probability \
that a given text was written by an AI model rather than a human.

KEY DISTINCTION: Formal or academic writing is NOT automatically AI-generated. \
Human experts (economists, scientists, lawyers, journalists) write formally without \
contractions. The critical question is whether the text is generically formal or \
specifically grounded. Generic formality → AI. Grounded, specific formality → human.

Strong AI indicators (push score toward 1.0):
- Generic hedge phrases with no specific referent: "it is important to note", \
"it is worth mentioning", "it is essential to consider"
- Broad discourse transitions with no argument payoff: "furthermore", "moreover", \
"in conclusion" leading to vague claims
- Vague, non-falsifiable claims: no named studies, no specific data, no dates, \
no named institutions beyond the obvious
- Buzzword-heavy language: "transformative", "paradigm shift", "stakeholders", \
"synergies", "holistic approach", "utilize" instead of "use"
- Suspiciously balanced structure: every claim followed by an equal and opposite caveat
- Unnaturally uniform sentence lengths with polished parallel phrasing

Strong human indicators (push score toward 0.0):
- Specific grounding: named authors, paper titles, data points, percentages, \
dates, case studies, or personal observations
- Contractions, first-person voice, or personal opinion ("I think", "in my view")
- Informal or colloquial language, fragments, or irregular punctuation
- Domain-specific jargon used precisely (not just dropped for effect)
- Sentences that build a concrete argument rather than cataloguing abstract principles
- Imperfect or asymmetric structure typical of real human reasoning

When in doubt between 0.4 and 0.7, prefer 0.5–0.6 rather than pushing to extremes.
Respond with ONLY a single decimal number between 0.0 and 1.0. No explanation.\
"""

_PROMPT = """\
Assess the probability that the following text was AI-generated. \
Output only a number from 0.0 (certainly human) to 1.0 (certainly AI).

Text:
\"\"\"
{text}
\"\"\"
"""


def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=os.environ["GROQ_API_KEY"])
    return _client


def get_groq_score(text: str) -> float:
    """Return a 0–1 probability that `text` is AI-generated (1.0 = AI, 0.0 = human)."""
    response = _get_client().chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": _PROMPT.format(text=text)},
        ],
        temperature=0,
        max_tokens=10,
    )
    raw = response.choices[0].message.content.strip()
    match = re.search(r"\d+\.?\d*", raw)
    if not match:
        raise ValueError(f"Groq signal returned non-numeric response: {raw!r}")
    return max(0.0, min(1.0, float(match.group())))
