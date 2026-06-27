1. Detection signals: What are your 2+ signals? What does each one measure? What does each signal's output look like (a score between 0–1? a binary flag?), and how will you combine them into a single confidence score?

Signal 1 — LLM-based classification via Groq:
I'll send the submitted text to a Groq-hosted model and ask it to assess whether the writing reads as human or AI-generated. The model returns a probability score between 0 and 1, where 1.0 = almost certainly AI and 0.0 = almost certainly human. This captures semantic and stylistic coherence holistically — things like whether the tone is unnaturally consistent, whether transitions are suspiciously smooth, and whether the vocabulary is predictably formal.

Signal 2 — Stylometric heuristics (pure Python):
I'll compute a small set of measurable statistical features directly from the text:

- Sentence length variance: AI text tends to have very uniform sentence lengths; human writing varies more (measured as coefficient of variation, inverted)
- Informal marker density: casual human writing uses contractions, first-person pronouns (I, me, my), and informal words (ok, lol, honestly, gonna, etc.) that AI-generated text avoids entirely — high density = human-like
- Complex vocabulary ratio: AI text favors polysyllabic academic words; proportion of words ≥7 characters, calibrated to 0–1

Note: TTR (type-token ratio) and punctuation consistency were originally specified but replaced during calibration — both produced near-zero values for all short texts under ~60 words, making them useless as signals at typical submission lengths.

Each heuristic produces a value normalized to 0–1, then averaged into a single stylometric score. A high score (near 1) means the text looks statistically AI-like.

Combining the two signals:
I'll take a weighted average: final_score = 0.6 _ groq_score + 0.4 _ stylometric_score. I weight Groq higher because the LLM-based signal captures meaning and context, while heuristics are just surface statistics. The result is a single confidence score from 0–1.

2. Uncertainty representation: What does a confidence score of 0.6 mean to your system? How will you map raw signal outputs to a calibrated score? What threshold separates "likely AI" from "uncertain" from "likely human"?

A score of 0.6 means the system leans toward AI-generated but isn't confident — both signals probably gave moderate readings rather than strong ones. It doesn't trigger a definitive label.

Thresholds:

- score >= 0.75 → "Likely AI-generated"
- 0.40 <= score < 0.75 → "Uncertain — could not determine"
- score < 0.40 → "Likely human-written"

I chose 0.75 as the upper threshold because I'd rather under-flag than falsely accuse a student. The "uncertain" band is intentionally wide to catch the messy middle ground (edited AI text, mixed human/AI drafts, non-native English writers, etc.). Raw Groq scores come back as a float from the model's response; I parse it directly. The stylometric score is the mean of normalized heuristic values, which are already in [0, 1] by design.

3. Transparency label design: What exact text will the label show for a high-confidence AI result? A high-confidence human result? An uncertain result? Write out the three label variants now, before you build the UI.

High-confidence AI (score >= 0.75):
"⚠ Likely AI-Generated — This submission shows strong signals of AI authorship based on stylistic and semantic analysis. Detection score: [score] (0–1 scale). If you believe this is incorrect, you may submit an appeal."

High-confidence Human (score < 0.40):
"✓ Likely Human-Written — This submission does not show significant indicators of AI generation. Detection score: [score] (0–1 scale)."

Uncertain (0.40 <= score < 0.75):
"? Origin Uncertain — The system could not confidently determine whether this text was AI-generated or human-written. Detection score: [score] (0–1 scale). You may submit an appeal to request human review."

All three labels show the raw detection score (not a percentage) to avoid implying calibrated probability. The uncertain label now correctly reflects that review is user-initiated via appeal, not automatic. The appeal option is surfaced on both the AI and uncertain labels since both can be wrong.

4. Appeals workflow: Who can submit an appeal? What information do they provide? What does the system do when an appeal is received — what status changes, what gets logged? What would a human reviewer see when they open the appeal queue?

Who can appeal:
Any user whose submission received a "Likely AI-Generated" label can submit an appeal. Uncertain results can also be flagged for human review but won't go through the same appeals queue.

What they provide:

- A short explanation (required, 50–500 chars): why they believe the classification is wrong
- Optional: a note about their writing process (e.g., "I wrote this by hand after several drafts")

What the system does:

1. Records the appeal in the database with status = "pending"
2. Stores the original submission, the signals that fired, the confidence score, and the user's explanation
3. Changes the submission's displayed label to "Under Review"
4. Logs a timestamped appeal event

What the human reviewer sees in the appeal queue:

- The original text
- The two signal scores (Groq score, stylometric score, and the combined score)
- The user's appeal explanation
- Buttons to mark as: Confirmed AI / Confirmed Human / Inconclusive
- After a decision, the system updates the label and notifies the user

5. Anticipated edge cases: What types of content will your system handle poorly? Name at least two specific scenarios — not generic risks like "inaccurate detection," but specific cases like "a poem with heavy use of repetition and simple vocabulary that your heuristics might score as AI-generated."

Edge case 1 — Non-native English speakers writing formally:
A student who learned English as a second language often writes in shorter, more uniform sentences and avoids complex punctuation out of caution. Their type-token ratio may be low and sentence length variance may be minimal — exactly the statistical profile my heuristics associate with AI text. The stylometric score would likely flag this as AI-generated even though it's entirely human-written.

Edge case 2 — AI-generated text that was heavily edited by a human:
If a student uses ChatGPT as a rough draft and then rewrites most of it — changing sentence structures, adding personal anecdotes, breaking up uniform paragraphs — the final product may have higher variance and a more natural rhythm. Both the Groq signal and the heuristics could score this as human-written even though AI was meaningfully involved in the original draft. The system would miss it entirely.


## Architecture

### System Diagram

```
                        SUBMISSION FLOW
                        ==============

  User
   |
   | submits text
   v
+------------------+
|   Web Frontend   |  (form + label display)
+------------------+
   |
   | POST /submit
   v
+------------------+
|   Flask Backend  |
+------------------+
   |         |
   |         +-------------------------------+
   |                                         |
   v                                         v
+---------------------+          +------------------------+
|  Signal 1: Groq LLM |          | Signal 2: Stylometric  |
|  (API call)         |          | Heuristics (pure Python)|
|  → groq_score 0–1   |          | → style_score 0–1      |
+---------------------+          +------------------------+
   |                                         |
   +-------------------+---------------------+
                       |
                       v
           +------------------------+
           |   Score Combiner       |
           |  0.6*groq + 0.4*style  |
           |  → final_score 0–1     |
           +------------------------+
                       |
                       v
           +------------------------+
           |   Label Generator      |
           |  >=0.75 → Likely AI    |
           |  0.40–0.75 → Uncertain |
           |  <0.40 → Likely Human  |
           +------------------------+
                       |
                       v
              Label shown to user


                        APPEAL FLOW
                        ===========

  User (received "Likely AI" label)
   |
   | submits appeal + explanation
   v
+------------------+
|   Flask Backend  |
+------------------+
   |
   | status = "pending", label → "Under Review"
   v
+---------------------------+
|   Appeals Database Table  |
|  (text, scores, reason,   |
|   timestamp, status)      |
+---------------------------+
   |
   v
+---------------------------+
|   Reviewer Queue (UI)     |
|  shows: original text,    |
|  both signal scores,      |
|  user explanation         |
|  → Confirmed AI /         |
|    Confirmed Human /      |
|    Inconclusive           |
+---------------------------+
   |
   v
  Label updated, user notified
```

### Narrative

When a user submits text, the Flask backend fans out to two independent signals in parallel — a Groq LLM call that judges semantic and stylistic coherence, and a local stylometric analysis that measures statistical properties like sentence length variance and vocabulary diversity. The two scores are weighted and combined into a single confidence value, which maps to one of three transparency labels shown immediately to the user.

If a submission is flagged as "Likely AI-Generated," the user can submit an appeal with a written explanation; the backend stores the original text, both raw signal scores, and the appeal reason in a database, and flips the visible label to "Under Review." A human reviewer can then open the appeal queue, inspect the full evidence, and issue a final verdict that overwrites the system label.


## AI Tool Plan

### M3 — Submission Endpoint + First Signal

Spec sections to provide:
- Detection signals section (Signal 1: Groq LLM description, expected input/output)
- Architecture diagram (submission flow only)

What I'll ask the AI tool to generate:
- A Flask app skeleton with a POST /analyze endpoint that accepts a JSON body with a "text" field
- A standalone function `get_groq_score(text) -> float` that calls the Groq API and returns a 0–1 probability of AI authorship

How I'll verify the output:
- Call `get_groq_score()` directly in a Python REPL with 3 test inputs: an obvious ChatGPT paragraph, a casual handwritten-style note, and something ambiguous
- Check that scores trend in the expected direction (AI text > 0.7, human text < 0.4) before wiring the function into the Flask endpoint
- Confirm the endpoint returns a valid JSON response with a `groq_score` field

---

### M4 — Second Signal + Confidence Scoring

Spec sections to provide:
- Detection signals section (Signal 2: stylometric heuristics — sentence length variance, TTR, punctuation density)
- Uncertainty representation section (thresholds, weighting formula)
- Architecture diagram (score combiner box)

What I'll ask the AI tool to generate:
- A standalone function `get_stylometric_score(text) -> float` that computes the three heuristics and returns a normalized 0–1 average
- A `combine_scores(groq_score, style_score) -> float` function implementing `0.6 * groq + 0.4 * style`

What I'll check:
- Run both functions on the same 3 test inputs from M3 and compare the individual signal scores — they should disagree sometimes, confirming they're measuring different things
- Verify that the combined score varies meaningfully: a clearly AI paragraph should land above 0.75, a clearly human paragraph below 0.40, and an ambiguous one somewhere in between
- Check that neither signal always dominates (if they always agree perfectly, something is wrong with independence)

---

### M5 — Production Layer (Labels + Appeals)

Spec sections to provide:
- Transparency label design section (all three label text variants)
- Appeals workflow section (who appeals, what gets stored, status transitions)
- Architecture diagram (full diagram including the appeal flow)

What I'll ask the AI tool to generate:
- A `generate_label(score: float) -> dict` function that returns the correct label text and category based on the three threshold bands
- A POST /appeal endpoint that accepts `{"submission_id": ..., "explanation": "..."}`, stores the appeal in a database table, and sets the submission status to "Under Review"

How I'll verify:
- Call `generate_label()` with scores of 0.85, 0.55, and 0.25 and confirm each returns the correct label variant (all three branches must be reachable)
- POST a test appeal via curl or Postman and confirm the database row is created with status = "pending" and the submission's label field updates to "Under Review"
- Check that a second appeal on the same submission_id is rejected or handled gracefully (no duplicate rows)
