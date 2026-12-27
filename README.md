# NEXUS AI

A Flask-based web assistant backed by the Groq Chat Completions API, with local-device account tokens (`itsdangerous`), a 3-step File System Access API folder vault setup (`trial.html`), and a chat UI (`nexus.html`) that syncs `.nexus` and `nexus-chats.json` files to a chosen local folder[cite: 1, 2, 3, 4].

## Project Structure

- `nexus_server.py` — Flask server, signed token auth (`/api/auth/register`, `/api/auth/me`), Groq proxy (`/api/chat`), `/health`, and static routes.
- `login.html` — Registration/sign-in UI with client-side PBKDF2 password hashing and `localStorage` account storage[cite: 2].
- `trial.html` — First-time local folder vault onboarding using `showDirectoryPicker` and IndexedDB (`nexus-local-vault-v1`)[cite: 4].
- `nexus.html` — Chat interface with Markdown rendering (`marked`), themes, export/clear history, and folder vault sync[cite: 1].
- `tron.env` — Environment variables file (not committed; see below).
- `nexus2.png` — Brand icon/logo expected in the same directory as `nexus_server.py` (used by `/nexus2.png` and `/favicon.ico`)[cite: 1, 2, 3, 4].

## Setup

1. **Create and activate a virtual environment**

   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS / Linux:
   source .venv/bin/activate
