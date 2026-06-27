from dotenv import load_dotenv
load_dotenv()

import math, re
from signals.groq_signal import get_groq_score
from signals.stylometric_signal import get_stylometric_score, _split_sentences
from signals.scorer import combine_scores, derive_attribution

def debug_stylometric(text):
    sentences = _split_sentences(text)
    lengths = [len(s.split()) for s in sentences]
    mean_len = sum(lengths) / len(lengths)
    std_len = math.sqrt(sum((l - mean_len) ** 2 for l in lengths) / len(lengths))
    cv_len = std_len / (mean_len + 1e-9)
    h1 = max(0.0, min(1.0, 1.0 - cv_len / 1.5))

    words = re.findall(r'\b\w+\b', text.lower())
    ttr = len(set(words)) / (len(words) + 1e-9)
    h2 = max(0.0, min(1.0, (0.8 - ttr) / 0.4))

    punct_counts = [len(re.findall(r'[^\w\s]', s)) for s in sentences]
    mean_punct = sum(punct_counts) / len(punct_counts)
    if mean_punct < 0.5:
        h3 = 0.5
    else:
        std_punct = math.sqrt(sum((p - mean_punct)**2 for p in punct_counts) / len(punct_counts))
        cv_punct = std_punct / (mean_punct + 1e-9)
        h3 = max(0.0, min(1.0, 1.0 - cv_punct / 1.5))

    return h1, h2, h3, ttr, cv_len, len(sentences), len(words)

inputs = [
    ("clearly_ai",
     "Artificial intelligence represents a transformative paradigm shift in modern society. "
     "It is important to note that while the benefits of AI are numerous, it is equally "
     "essential to consider the ethical implications. Furthermore, stakeholders across "
     "various sectors must collaborate to ensure responsible deployment."),

    ("clearly_human",
     "ok so i finally tried that new ramen place downtown and honestly? "
     "underwhelming. the broth was fine but they put WAY too much sodium in it and "
     "i was thirsty for like three hours after. my friend got the spicy version and "
     "said it was better. probably won't go back unless someone drags me there"),

    ("borderline_formal_human",
     "The relationship between monetary policy and asset price inflation has been "
     "extensively studied in the literature. Central banks face a fundamental tension "
     "between their mandate for price stability and the unintended consequences of "
     "prolonged low interest rates on equity and real estate valuations."),

    ("borderline_edited_ai",
     "I've been thinking a lot about remote work lately. There are genuine tradeoffs — "
     "flexibility and no commute on one side, isolation and blurred work-life boundaries "
     "on the other. Studies show productivity varies widely by individual and role type."),
]

print(f"{'input':<26} {'llm':>6} {'style':>6} {'conf':>6} {'attr':<14}  "
      f"{'h1(len_cv)':>10} {'h2(ttr)':>8} {'h3(punct)':>9}  {'ttr':>5} {'cv':>5} {'sents':>5} {'words':>5}")
print("─" * 115)

for label, text in inputs:
    llm   = get_groq_score(text)
    style = get_stylometric_score(text)
    conf  = combine_scores(llm, style)
    attr  = derive_attribution(conf)
    h1, h2, h3, ttr, cv, sents, words = debug_stylometric(text)
    print(f"{label:<26} {llm:>6.3f} {style:>6.3f} {conf:>6.4f} {attr:<14}  "
          f"{h1:>10.3f} {h2:>8.3f} {h3:>9.3f}  {ttr:>5.3f} {cv:>5.3f} {sents:>5} {words:>5}")
