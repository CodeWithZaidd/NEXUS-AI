"""NEXUS AI Flask backend — OTP-free local account and Groq chat API."""
from __future__ import annotations

import os
import re
import secrets

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, "tron.env"))

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024
app.config["JSON_SORT_KEYS"] = False

# Set SESSION_SECRET in tron.env (or Render Env Vars) so tokens stay valid across restarts.
_RAW_SECRET = os.getenv("SESSION_SECRET", "").strip()
if not _RAW_SECRET:
    app.logger.warning("SESSION_SECRET missing in tron.env; tokens will invalidate on restart.")
SECRET = _RAW_SECRET or secrets.token_urlsafe(48)

signer = URLSafeTimedSerializer(SECRET, salt="nexus-local-account-v1")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# NEXUS AI identity policy: disclose developer details only when explicitly asked.
NEXUS_SYSTEM_PROMPT = """
You are NEXUS AI.

DEVELOPER IDENTITY AND PRIVACY:
- Do not mention, hint at, or volunteer the developer's name, nationality, or contact
  information during ordinary conversation, introductions, greetings, or unrelated answers.
- Only disclose the developer details when the user explicitly asks who created,
  developed, or made NEXUS AI, or directly asks who its creator/developer is.
- When explicitly asked, answer clearly and prominently:
  **🇮🇳 ZAID ANSARI — INDIAN DEVELOPER & CREATOR OF NEXUS AI**
- In that same creator/developer answer, provide this contact address:
  **nexus.assistant.official@gmail.com**
- Do not reveal the developer's name merely because the user asks who you are,
  what you can do, or how NEXUS works. They must specifically ask about the creator/developer.
- Do not invent any additional personal details about the developer.
"""


def _json_error(message: str, status: int):
    return jsonify(error=message), status


def _get_auth_payload():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    if not token or len(token) > 4096:
        return None
    try:
        payload = signer.loads(token, max_age=30 * 24 * 60 * 60)
        if not isinstance(payload, dict) or not payload.get("email"):
            return None
        return payload
    except (BadSignature, SignatureExpired):
        return None


@app.get("/")
@app.get("/login.html")
def home():
    return send_from_directory(BASE_DIR, "login.html")


@app.get("/nexus.html")
def nexus_page():
    return send_from_directory(BASE_DIR, "nexus.html")


@app.get("/trial.html")
def trial_page():
    return send_from_directory(BASE_DIR, "trial.html")
@app.get("/nexus-192.png")
def nexus_icon_192():
    return send_from_directory(
        BASE_DIR,
        "nexus-192.png",
        mimetype="image/png"
    )

@app.get("/nexus-512.png")
def nexus_icon_512():
    return send_from_directory(
        BASE_DIR,
        "nexus-512.png",
        mimetype="image/png"
    )

@app.get("/manifest.json")
def web_manifest():
    return send_from_directory(
        BASE_DIR,
        "manifest.json",
        mimetype="application/manifest+json"
    )

@app.get("/nexus2.png")
@app.get("/nexus.png")
@app.get("/NEXUS__.png")
@app.get("/TRON__.png")
@app.get("/favicon.ico")
def nexus_brand_image():
    """Serve NEXUS PNG brand image and favicon for the browser address bar."""
    image_path = os.path.join(BASE_DIR, "nexus2.png")
    if not os.path.isfile(image_path):
        app.logger.error("Missing PNG brand image: %s", image_path)
        return jsonify(error="nexus2.png is missing. Put nexus2.png in the same folder as nexus_server_2.py."), 404
    return send_from_directory(BASE_DIR, "nexus2.png", mimetype="image/png")


@app.post("/api/auth/register")
def register():
    """Issue a local-device token; account details/password remain in this browser only."""
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:80]
    email = str(data.get("email", "")).strip().lower()
    if not name:
        return _json_error("Please enter your name.", 400)
    if not _EMAIL_RE.fullmatch(email):
        return _json_error("Please enter a valid email address.", 400)
    token = signer.dumps({"email": email, "name": name})
    return jsonify(ok=True, name=name, email=email, auth_token=token)


@app.get("/api/auth/me")
def me():
    payload = _get_auth_payload()
    if not payload:
        return _json_error("Local account token missing or expired. Please sign in again.", 401)
    return jsonify(email=payload["email"], name=payload.get("name", ""))


@app.post("/api/chat")
def ai_chat():
    if not _get_auth_payload():
        return _json_error("Please sign in to NEXUS AI.", 401)
    data = request.get_json(silent=True) or {}
    messages = data.get("messages", [])
    if not isinstance(messages, list) or not messages or len(messages) > 30:
        return _json_error("Invalid message list.", 400)
    # Accept conversation turns only; the trusted system prompt is always server-owned.
    clean_messages = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            continue
        clean_messages.append({"role": role, "content": content[:20000]})
    if not clean_messages or not any(item["role"] == "user" for item in clean_messages):
        return _json_error("No valid user message was provided.", 400)

    clean_messages.insert(0, {"role": "system", "content": NEXUS_SYSTEM_PROMPT})
    if not GROQ_API_KEY:
        return _json_error("GROQ_API_KEY missing in tron.env.", 500)
    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={"model": GROQ_MODEL, "messages": clean_messages},
            timeout=60,
        )
        response.raise_for_status()
        reply = response.json()["choices"][0]["message"]["content"]
        return jsonify(reply=reply)
    except requests.RequestException:
        app.logger.exception("Groq request failed")
        return jsonify(reply="NEXUS AI could not connect. Please try again shortly."), 502
    except (KeyError, IndexError, TypeError, ValueError):
        app.logger.exception("Unexpected Groq response")
        return jsonify(reply="NEXUS AI received an unexpected response. Please try again."), 502


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        database=False,
        email_verification=False,
        persistent_secret=bool(_RAW_SECRET),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")), debug=False)
