# Provenance Guard

A two-signal AI-text detection API with a transparency label and appeals workflow. Accepts text submissions, runs two independent detection signals, returns a calibrated attribution label, and logs every decision to an auditable record.

---

## Table of Contents

1. [Setup](#setup)
2. [API Endpoints](#api-endpoints)
3. [Detection Signals](#detection-signals)
4. [Confidence Scoring](#confidence-scoring)
5. [Transparency Labels](#transparency-labels)
6. [Appeals Workflow](#appeals-workflow)
7. [Rate Limiting](#rate-limiting)
8. [Audit Log](#audit-log)
9. [Known Limitations](#known-limitations)

---

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # paste your GROQ_API_KEY
python app.py               # starts on http://127.0.0.1:5000
```

> **macOS note:** On Monterey and later, `localhost` may resolve to IPv6 and hit the AirPlay Receiver on port 5000. Use `127.0.0.1` in all curl commands.

---

## API Endpoints

| Method | Route     | Description                           |
| ------ | --------- | ------------------------------------- |
| POST   | `/submit` | Analyze a text submission             |
| POST   | `/appeal` | File an appeal on a flagged result    |
| GET    | `/log`    | View the 20 most recent audit entries |

### POST /submit

```bash
curl -s -X POST http://127.0.0.1:5000/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "Your text here.", "creator_id": "user-123"}' | python -m json.tool
```

**Request fields:**

| Field        | Type   | Required |
| ------------ | ------ | -------- |
| `text`       | string | yes      |
| `creator_id` | string | yes      |

**Response:**

```json
{
  "content_id": "288b4b33-0ce8-45eb-a49f-fb534f60981c",
  "creator_id": "demo-user",
  "attribution": "likely_ai",
  "confidence": 0.8463,
  "llm_score": 0.8,
  "style_score": 0.9157,
  "label": {
    "category": "likely_ai",
    "text": "⚠ Likely AI-Generated: This submission shows strong signals of AI authorship based on stylistic and semantic analysis. Detection score: 0.85 (0 to 1 scale). If you believe this is incorrect, you may submit an appeal."
  },
  "status": "classified"
}
```

### POST /appeal

```bash
curl -s -X POST http://127.0.0.1:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{"content_id": "288b4b33-...", "creator_reasoning": "I wrote this myself."}' | python -m json.tool
```

**Request fields:**

| Field               | Type   | Required |
| ------------------- | ------ | -------- |
| `content_id`        | string | yes      |
| `creator_reasoning` | string | yes      |

**Response:**

```json
{
  "content_id": "288b4b33-...",
  "status": "under_review",
  "message": "Your appeal has been received and will be reviewed."
}
```

Returns `404` if the `content_id` does not exist. Returns `409` if an appeal is already pending for that submission.

### GET /log

```bash
curl -s http://127.0.0.1:5000/log | python -m json.tool
```

Returns `{"entries": [...]}`, showing the 20 most recent submissions with appeal events merged into their original record.

---

## Detection Signals

### Why two signals?

A single signal, whether LLM-based or statistical, is easy to fool and hard to trust. An LLM classifier can be miscalibrated on unusual text types; stylometric heuristics can misfire on formal human writing. Using two genuinely independent signals means the system can express meaningful uncertainty when they disagree, rather than projecting false confidence.

The two signals measure fundamentally different properties: one is semantic (does the writing _feel_ AI-generated?) and the other is structural (do the statistics _look_ AI-generated?). That independence is what makes combining them informative.

---

### Signal 1: LLM Classification via Groq (weight: 0.6)

**What it measures:** Sends the submitted text to `llama-3.3-70b-versatile` via the Groq API with a zero-temperature prompt asking for a 0 to 1 probability of AI authorship. The model captures holistic semantic properties like unnatural tone consistency, suspiciously smooth transitions, and predictably formal vocabulary that are hard to operationalize as statistics.

**Output:** A float in [0.0, 1.0]. 1.0 = almost certainly AI-generated, 0.0 = almost certainly human-written.

**Why this signal:** An LLM trained on vast amounts of both human and AI text has internalized the subtle stylistic and semantic patterns that distinguish them. It's the strongest single signal available without a purpose-trained classifier. It's weighted 0.6 (higher than the stylometric signal) because it captures meaning and context, not just surface statistics.

**Weakness:** The model's confidence can be inconsistent on short texts ((fewer than 2 or 3 sentences) and may be biased toward flagging formal or academic writing regardless of origin.

---

### Signal 2: Stylometric Heuristics (weight: 0.4)

**What it measures:** Three pure-Python metrics computed directly from the text, each normalized to [0, 1] and averaged into a single score. High score = statistically AI-like.

**Heuristic 1: Sentence length variance**
AI-generated text tends to have very uniform sentence lengths. Human writing varies more, mixing short punchy sentences with longer ones. Measured as the coefficient of variation (std / mean) of word counts per sentence; low CV means high AI score.

**Heuristic 2: Informal marker density**
Casual human writing is full of contractions ("won't", "I've"), first-person pronouns ("I", "my", "me"), and informal vocabulary ("ok", "honestly", "lol", "gonna"). AI-generated text almost never uses these. High informal density means low AI score.

**Heuristic 3: Complex vocabulary ratio**
AI text favors polysyllabic academic words. Measured as the proportion of words with 7 or more characters; calibrated range [10%, 35%] maps to [0.0, 1.0].

**Why these heuristics (and what was discarded):** The original spec called for type-token ratio (TTR) and punctuation consistency. Both were tested and discarded: TTR is always near 1.0 for short texts (<60 words) regardless of origin, producing a constant near-zero signal. Punctuation consistency measured whether sentences ended with one mark, which is trivially true for all text. The three heuristics above were chosen because they produce meaningfully different values for clearly AI vs. clearly human text at typical submission lengths.

**Weakness:** Formal human writing (academic essays, legal documents) can score high on all three heuristics and look statistically indistinguishable from AI output. This is a documented limitation, not a bug; it is why the uncertain band exists and appeals are surfaced on those results.

---

## Confidence Scoring

**Formula:** `confidence = 0.6 × llm_score + 0.4 × style_score`

The LLM signal is weighted higher because it captures meaning; the stylometric signal is weighted lower because it measures only surface statistics. Together they're harder to fool than either alone.

**Thresholds:**

| Confidence  | Attribution    |
| ----------- | -------------- |
| >= 0.75      | `likely_ai`    |
| 0.40 to 0.74 | `uncertain`    |
| < 0.40      | `likely_human` |

The uncertain band is intentionally wide. The system is designed to under-flag rather than falsely accuse. A `likely_ai` result requires both signals to lean strongly toward AI.

---

### Example Submissions

**High-confidence case (clearly AI-generated):**

> _"Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."_

```
llm_score:   0.80   (LLM strongly flags this)
style_score: 0.92   (uniform sentences, zero informal markers, dense academic vocabulary)
confidence:  0.85   -> likely_ai
```

**Lower-confidence case (clearly human-written):**

> _"ok so i finally tried that new ramen place downtown and honestly? underwhelming. the broth was fine but they put WAY too much sodium in it and i was thirsty for like three hours after. my friend got the spicy version and said it was better. probably wont go back unless someone drags me there"_

```
llm_score:   0.20   (LLM reads it as clearly human)
style_score: 0.26   (high sentence variance, heavy informal markers, simple vocabulary)
confidence:  0.22   -> likely_human
```

These two results span most of the confidence range (0.22 to 0.85), showing the scoring produces meaningful variation across genuinely different inputs.

---

### What would change for real deployment

- **Calibration:** The current thresholds (0.75 / 0.40) were chosen conservatively based on a small test set. A production system would need a labeled dataset to tune thresholds against actual false-positive and false-negative rates.
- **Signal weights:** The 0.6/0.4 split was chosen based on intuition. In production, the weights would be learned from data.
- **Longer texts only:** Both signals are more reliable on texts over ~100 words. A real system would either reject very short submissions or flag them as "insufficient length to assess" rather than guessing.
- **Purpose-trained classifier:** The LLM used here is a general-purpose model prompted to detect AI. A fine-tuned classifier trained specifically on human vs. AI text pairs would be more reliable and cheaper per call.
- **Persistent storage:** The audit log is currently a flat JSONL file with in-memory appeal state. Production needs a real database (Postgres, SQLite at minimum) with indexed lookups and atomic updates.
- **Auth on /log and /appeal:** Both endpoints are currently open. In production, /log requires reviewer credentials and /appeal requires proof of submission ownership.

---

## Transparency Labels

All three label variants, exactly as returned by the API:

**`likely_ai` (confidence >= 0.75)**

```
⚠ Likely AI-Generated: This submission shows strong signals of AI authorship
based on stylistic and semantic analysis. Detection score: 0.85 (0 to 1 scale).
If you believe this is incorrect, you may submit an appeal.
```

**`likely_human` (confidence < 0.40)**

```
✓ Likely Human-Written: This submission does not show significant indicators
of AI generation. Detection score: 0.22 (0 to 1 scale).
```

**`uncertain` (confidence 0.40 to 0.74)**

```
? Origin Uncertain: The system could not confidently determine whether this
text was AI-generated or human-written. Detection score: 0.62 (0 to 1 scale).
You may submit an appeal to request human review.
```

All three labels show the raw detection score (not a percentage) to avoid implying calibrated probability. The appeal option is surfaced on both `likely_ai` and `uncertain` results since both can be wrong.

---

## Appeals Workflow

Any submission labeled `likely_ai` or `uncertain` can be appealed. The submitter provides a written explanation; the system logs it alongside the original classification scores and marks the record `under_review`.

**To file an appeal:**

```bash
curl -s -X POST http://127.0.0.1:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{
    "content_id": "PASTE-CONTENT-ID-HERE",
    "creator_reasoning": "I wrote this myself from personal experience."
  }' | python -m json.tool
```

**What a reviewer sees in `/log`:**

```json
{
  "content_id": "6535913d-...",
  "creator_id": "test-user-1",
  "timestamp": "2026-06-27T19:37:00.511Z",
  "attribution": "likely_ai",
  "confidence": 0.8463,
  "llm_score": 0.8,
  "style_score": 0.9157,
  "status": "under_review",
  "appeal_reasoning": "I wrote this myself from personal experience. I am a non-native English speaker and my writing style may appear more formal than typical.",
  "appeal_timestamp": "2026-06-27T19:39:58.317Z"
}
```

The reviewer sees the original text's two signal scores alongside the creator's explanation, which gives enough context to make a judgment without re-running the system.

---

## Rate Limiting

The `/submit` endpoint is limited to **10 requests per minute** and **100 requests per day** per IP address.

**Reasoning:** A writer submitting their own work rarely needs more than a few submissions per minute. Ten per minute is generous for legitimate use. A flooding script would exhaust the per-minute window in under a second; 100 per day prevents sustained bulk scanning without blocking a full day's worth of genuine use.

**Verification: 12 rapid requests (10/minute limit)**

```
200
200
200
200
200
200
200
200
200
200
429
429
```

Requests 1 through 10 succeed. Requests 11 and 12 are rejected with HTTP 429 Too Many Requests.

---

## Audit Log

Every `/submit` call appends a structured JSON line to `audit.log`. Every `/appeal` call appends a second event that is merged into the original entry when `/log` is queried.

**Four entries from `GET /log` (three label categories plus one appealed submission):**

```json
{"content_id": "288b4b33-...", "creator_id": "demo-user", "timestamp": "2026-06-27T19:41:12.345Z", "attribution": "likely_ai", "confidence": 0.8463, "llm_score": 0.8, "style_score": 0.9157, "status": "classified"}
{"content_id": "b354c4ed-...", "creator_id": "demo-user", "timestamp": "2026-06-27T19:41:38.210Z", "attribution": "likely_human", "confidence": 0.2232, "llm_score": 0.2, "style_score": 0.2581, "status": "classified"}
{"content_id": "47f3163a-...", "creator_id": "demo-user", "timestamp": "2026-06-27T19:41:55.876Z", "attribution": "uncertain", "confidence": 0.6173, "llm_score": 0.4, "style_score": 0.9432, "status": "classified"}
{"content_id": "6535913d-...", "creator_id": "test-user-1", "timestamp": "2026-06-27T19:37:00.511Z", "attribution": "likely_ai", "confidence": 0.8463, "llm_score": 0.8, "style_score": 0.9157, "status": "under_review", "appeal_reasoning": "I wrote this myself from personal experience. I am a non-native English speaker and my writing style may appear more formal than typical.", "appeal_timestamp": "2026-06-27T19:39:58.317Z"}
```

---

## Known Limitations

**Formal human writing will get flagged as uncertain or likely AI, and there is a specific reason why.**

When I tested the system on an academic paragraph about monetary policy (clearly human-written), the stylometric score came back at 0.94. That's higher than some of the obviously AI-generated text. The reason is that two of my three heuristics (complex vocabulary ratio and informal marker density) measure formality, not AI origin. A paragraph written by an economics professor will have lots of long words and zero contractions, which is exactly what my system associates with AI. The style signal genuinely cannot tell the difference between "formal human" and "AI-generated" because they look the same statistically.

The LLM signal (0.40 for that text) partially corrected for this, but the combined score still landed at 0.62, which is `uncertain`, not `likely_human`. A non-native English speaker who writes carefully and formally would probably get the same result. The appeal option is intentionally surfaced on uncertain results for exactly this reason, but the system shouldn't be treating careful human writing as suspicious in the first place.

**Lightly edited AI output slips through.**

The "I've been thinking about remote work" example scored 0.39 (likely_human). The LLM gave it a 0.20 because the first-person framing and hedged phrasing ("There are genuine tradeoffs") read as personal opinion rather than AI output. But the original draft was AI-generated. Once someone adds "I've been thinking" and "honestly" to an AI paragraph, both signals get confused. The LLM reads it as human because of the informal framing, and the stylometric signal partially agrees. This is probably the hardest case to fix without a fundamentally different approach.

---

## Spec Reflection

**One way the spec helped:** Planning the two signals as genuinely independent before writing any code actually mattered. When I ran the first scoring test, the LLM scored the obvious AI text at 0.80 but the stylometric signal only gave it 0.47. My first instinct was that something was broken. But because I had written in the planning doc that the signals _should_ sometimes disagree, and that disagreement is what makes combining them informative. I recognized this as expected behavior rather than a bug. The planning forced me to think about what "independent" actually means before I saw the data, which changed how I interpreted the results.

**One way the implementation diverged:** The spec called for type-token ratio (TTR) and punctuation consistency as the two stylometric heuristics. I tested both and they scored 0.000 for every single input, across all four test texts whether AI or human alike. The reason is that for short texts (under 60 words), almost every word is unique regardless of origin, so TTR is always near 1.0. Punctuation consistency just measured whether each sentence ended with one punctuation mark, which is trivially true. I replaced both with informal marker density and complex vocabulary ratio, which actually produced different values across inputs. The spec was right that I needed two structural heuristics; it just didn't anticipate that the specific ones I chose wouldn't work at typical submission lengths.

---

## AI Tool Usage

**Instance 1: Initial stylometric signal (TTR and punctuation consistency)**

I gave the AI my planning.md spec describing Signal 2 and asked it to generate a `get_stylometric_score(text)` function. It produced a clean implementation using TTR and punctuation consistency exactly as the spec described. When I ran the test script on four inputs, both `h2` and `h3` came back 0.000 for every single input. The function was technically correct; it implemented what I asked for, but the heuristics themselves didn't work on short texts.

I went into the code, figured out why (TTR always > 0.8 for short texts, punctuation consistency basically measuring nothing), and replaced h2 with informal marker density and h3 with complex vocabulary ratio. The AI gave me the structure; I had to diagnose and fix the actual calibration.

**Instance 2: Groq prompt design**

I asked the AI to write the `get_groq_score` function including the prompt. It generated a prompt that asked the model to "analyze the text and determine AI probability." The first version did not constrain the output format tightly; it said "respond with a number" but didn't prevent the model from adding explanation. In testing, the model occasionally returned things like "0.8, this text shows signs of..." which broke the float parsing.

I changed the prompt to add `max_tokens=10` and `temperature=0`, and rewrote the instruction to say "Output only the number. Do not explain your reasoning." I also added a regex fallback (`re.search(r"\d+\.?\d*", raw)`) to extract the number even if the model added a stray word before or after. The AI gave me a working skeleton; I tightened the output contract so it would be reliable in practice.
