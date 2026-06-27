import json
import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, jsonify, request

from signals.groq_signal import get_groq_score
from signals.stylometric_signal import get_stylometric_score
from signals.scorer import combine_scores, derive_attribution

load_dotenv()

app = Flask(__name__)

AUDIT_LOG = "audit.log"


def _write_audit(record: dict) -> None:
    with open(AUDIT_LOG, "a") as f:
        f.write(json.dumps(record) + "\n")


def _get_log(limit: int = 20) -> list:
    if not os.path.exists(AUDIT_LOG):
        return []
    with open(AUDIT_LOG) as f:
        lines = [line.strip() for line in f if line.strip()]
    entries = []
    for line in lines:
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return entries[-limit:]


@app.route("/submit", methods=["POST"])
def submit():
    data = request.get_json(silent=True)
    if not data or "text" not in data or "creator_id" not in data:
        return jsonify({"error": "Request body must include 'text' and 'creator_id' fields."}), 400

    text = data["text"].strip()
    if not text:
        return jsonify({"error": "'text' field cannot be empty."}), 400

    content_id = str(uuid.uuid4())
    llm_score = get_groq_score(text)
    style_score = get_stylometric_score(text)
    confidence = combine_scores(llm_score, style_score)
    attribution = derive_attribution(confidence)

    _write_audit({
        "content_id": content_id,
        "creator_id": data["creator_id"],
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "attribution": attribution,
        "confidence": confidence,
        "llm_score": llm_score,
        "style_score": style_score,
        "status": "classified",
    })

    return jsonify({
        "content_id": content_id,
        "creator_id": data["creator_id"],
        "attribution": attribution,
        "confidence": confidence,
        "llm_score": llm_score,
        "style_score": style_score,
        "status": "classified",
    })


@app.route("/log", methods=["GET"])
def log():
    return jsonify({"entries": _get_log()})


if __name__ == "__main__":
    app.run(debug=True)
