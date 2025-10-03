# gpt.py
import json
import os
from typing import Dict, Any, List, Optional

import requests
from logger import get_logger

log = get_logger(__name__)

MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "").strip()
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "mistral-large-latest").strip()
MISTRAL_CHAT_URL = "https://api.mistral.ai/v1/chat/completions"

if not MISTRAL_API_KEY:
    log.warning("MISTRAL_API_KEY is not set. The LLM calls will fail until it's provided.")

# -------------------- SYSTEM PROMPTS --------------------

GOALS_SYSTEM_PROMPT = """You are an expert career planner.
Given a user's role, produce exactly four concise, high-impact, next-year goals.

Return STRICT JSON only, no markdown, no prose:
{
  "goals": [
    {"id":"<kebab-case-slug>","label":"<short readable label>"},
    {"id":"...","label":"..."},
    {"id":"...","label":"..."},
    {"id":"...","label":"..."}
  ]
}
Validation rules:
- Exactly 4 items.
- 'id' must be a short kebab-case slug.
- 'label' must be under 120 characters.
"""

NEXT_Q_SYSTEM_PROMPT = """
You are an onboarding assistant for technical roles.

Given the user's role and their last answer, generate 3–5 sharp follow-up questions
to advance discovery. Prefer multiple-choice options.

STRICT OUTPUT FORMAT (JSON only, no extra text):
{
  "questions": [
    {
      "question_text": "string",
      "options": ["string", "string", "..."]   // REQUIRED; 2–7 items
    },
    ...
  ]
}

Authoring rules:
- Keep questions unambiguous and specific.
- If asking about tools/stacks, include common vendor options plus "Other".
- Tailor content to the provided role and last answer.
- Avoid duplicates and yes/no questions unless meaningful with options like ["Yes", "Partially", "No"].
"""

# -------------------- LLM CALL HELPER --------------------

def _call_mistral(messages: List[Dict[str, str]], temperature: float = 0.3, timeout: int = 40) -> Optional[str]:
    """
    Calls Mistral's Chat Completions API and returns the assistant message content (string),
    or None on failure. We purposefully avoid extra dependencies and use requests.
    """
    try:
        headers = {
            "Authorization": f"Bearer {MISTRAL_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": MISTRAL_MODEL,
            "messages": messages,
            "temperature": temperature,
        }
        resp = requests.post(MISTRAL_CHAT_URL, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        # Structure: {"choices":[{"message":{"role":"assistant","content":"..."}, ...}], ...}
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        log.exception("Mistral API call failed: %s", e)
        return None

def _chat_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    raw = _call_mistral(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
    log.info("RAW LLM OUTPUT: %s", raw)   # 👈 add this

    if not raw:
        return {"questions": []}

    # Clean fences
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        candidates = [p for p in parts if "{" in p and "}" in p]
        if candidates:
            text = max(candidates, key=len).strip()

    try:
        return json.loads(text)
    except Exception as e:
        log.error("Parse error: %s | RAW: %s", e, raw)
        return {"questions": []}


# -------------------- PUBLIC FUNCTIONS --------------------

def generate_goals_for_role(role: str) -> List[Dict[str, str]]:
    """
    Returns: [{"id": "...", "label": "..."}, ...] (exactly 4 when model complies)
    """
    user_msg = f'Role: "{role}"'
    payload = _chat_json(GOALS_SYSTEM_PROMPT, user_msg)
    goals = payload.get("goals", [])

    # Defensive normalization
    out: List[Dict[str, str]] = []
    for g in goals:
        gid = (g.get("id") or "").strip()
        label = (g.get("label") or "").strip()
        if gid and label:
            out.append({"id": gid, "label": label})

    return out

def generate_next_question(role: str, last_answer: str) -> Dict[str, Any]:
    """
    Returns dict: {"questions": [ {"1.question_text": "...", "options": [...]}, ... ]}
    Number is part of the JSON key (1.question_text, 2.question_text, ...).
    """
    user_msg = f"Role: {role}\nLast answer: {last_answer}"
    payload = _chat_json(NEXT_Q_SYSTEM_PROMPT, user_msg)

    questions_out: List[Dict[str, Any]] = []
    for idx, q in enumerate(payload.get("questions", []), start=1):
        qt = (q.get("question_text") or "").strip()
        opts = q.get("options") or []
        if isinstance(opts, list):
            opts = [str(o).strip() for o in opts if str(o).strip()]

        if qt and opts:
            key_name = f"{idx}.question_text"   # 👈 dynamic key with number
            questions_out.append({
                key_name: qt,
                "options": opts
            })

    return {"questions": questions_out}
