# app.py
"""
Flask API
---------
Endpoints:
- GET  /health
- POST /goals           -> Body: {"role": "<Current Role>"}; returns 4 goal options
- POST /next-question   -> Body: {"role": "<role>", "last_answer": "<string>"}; 
                           returns MULTIPLE onboarding questions with options:
                           {
                             "questions": [
                               {"question_text": "...", "options": ["...", "..."]},
                               ...
                             ]
                           }

Run locally:
    python app.py
Or:
    sh run.sh
Or:
    gunicorn -w 2 -b 0.0.0.0:8000 wsgi:app
"""

import os
from flask import Flask, jsonify, request
from dotenv import load_dotenv

from gpt import generate_goals_for_role, generate_next_question
from logger import get_logger

# Load .env first
load_dotenv()
log = get_logger(__name__)

app = Flask(__name__)

# ----------------- ROUTES -----------------

@app.get("/health")
def health():
    return jsonify({"status": "ok"}), 200


@app.post("/goals")
def goals():
    """
    Body: {"role": "Data Scientist / ML Engineer"}
    Returns: {"role": "...", "goals": [{id,label},...]}
    """
    try:
        data = request.get_json(silent=True) or {}
        role = (data.get("role") or "").strip()
        if not role:
            return jsonify({"error": "Missing 'role' in JSON body"}), 400

        log.info("Generating goals for role=%s", role)
        goals = generate_goals_for_role(role)
        return jsonify({"role": role, "goals": goals}), 200
    except Exception as e:
        log.exception("Error in /goals: %s", e)
        return jsonify({"error": "Internal Server Error"}), 500


@app.post("/next-question")
def next_question():
    """
    Body: {"role": "<role>", "last_answer": "<string>"}
    Returns (from LLM, not hardcoded):
    {
      "questions": [
        {"question_text": "...", "options": ["...", "..."]},
        ...
      ]
    }
    """
    try:
        data = request.get_json(silent=True) or {}
        role = (data.get("role") or "").strip()
        last_answer = (data.get("last_answer") or "").strip()

        if not role:
            return jsonify({"error": "Missing 'role' in JSON body"}), 400
        if not last_answer:
            return jsonify({"error": "Missing 'last_answer' in JSON body"}), 400

        payload = generate_next_question(role, last_answer)  # returns {"questions": [...]}
        # Basic shape validation (defensive)
        if not isinstance(payload, dict) or "questions" not in payload or not isinstance(payload["questions"], list):
            log.error("LLM returned unexpected shape: %s", payload)
            return jsonify({"error": "Upstream response format error"}), 502

        return jsonify(payload), 200
    except Exception as e:
        log.exception("Error in /next-question: %s", e)
        return jsonify({"error": "Internal Server Error"}), 500


# ----------------- MAIN ENTRY -----------------

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=True)
