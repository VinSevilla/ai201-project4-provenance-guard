import json
import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from signals.groq_signal import get_groq_score
from signals.stylometric_signal import get_stylometric_score
from signals.scorer import combine_scores, derive_attribution, generate_label

load_dotenv()

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)

AUDIT_LOG = "audit.log"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _write_audit(record: dict) -> None:
    with open(AUDIT_LOG, "a") as f:
        f.write(json.dumps(record) + "\n")


def _get_log(limit: int = 20) -> list:
    if not os.path.exists(AUDIT_LOG):
        return []
    with open(AUDIT_LOG) as f:
        lines = [line.strip() for line in f if line.strip()]

    # Merge events per content_id in arrival order; later events override earlier fields.
    seen: dict = {}
    order: list = []
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        cid = event.get("content_id", "")
        if cid not in seen:
            seen[cid] = dict(event)
            order.append(cid)
        else:
            seen[cid].update(event)

    return [seen[cid] for cid in order][-limit:]


@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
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
    label = generate_label(confidence)

    _write_audit({
        "content_id": content_id,
        "creator_id": data["creator_id"],
        "timestamp": _now(),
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
        "label": label,
        "status": "classified",
    })


@app.route("/appeal", methods=["POST"])
def appeal():
    data = request.get_json(silent=True)
    if not data or "content_id" not in data or "creator_reasoning" not in data:
        return jsonify({"error": "Request body must include 'content_id' and 'creator_reasoning' fields."}), 400

    content_id = data["content_id"]
    reasoning = data["creator_reasoning"].strip()
    if not reasoning:
        return jsonify({"error": "'creator_reasoning' field cannot be empty."}), 400

    # Verify the content_id exists and check its current status.
    existing = {e["content_id"]: e for e in _get_log(limit=10000)}
    if content_id not in existing:
        return jsonify({"error": f"No submission found with content_id '{content_id}'."}), 404
    if existing[content_id].get("status") == "under_review":
        return jsonify({"error": "An appeal for this submission is already under review."}), 409

    _write_audit({
        "content_id": content_id,
        "status": "under_review",
        "appeal_reasoning": reasoning,
        "appeal_timestamp": _now(),
    })

    return jsonify({
        "content_id": content_id,
        "status": "under_review",
        "message": "Your appeal has been received and will be reviewed.",
    })


@app.route("/log", methods=["GET"])
def log():
    return jsonify({"entries": _get_log()})


if __name__ == "__main__":
    app.run(debug=True)
