"""Small Gemini client: JSON out, retries, no SDK."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
FALLBACK = "gemini-flash-lite-latest"   # used when the main model is overloaded (429/503)


def generate_json(prompt: str, schema: dict, model: str = MODEL, temperature: float = 0.0) -> dict:
    try:
        return _call(prompt, schema, model, temperature)
    except (urllib.error.HTTPError, OSError) as e:   # overloaded, or too slow to answer
        if getattr(e, "code", 503) in (429, 500, 503) and model != FALLBACK:
            return _call(prompt, schema, FALLBACK, temperature)
        raise


last_model = ""   # which model gave the last answer, for the eval report


def _call(prompt: str, schema: dict, model: str, temperature: float) -> dict:
    global last_model
    key = os.environ["GEMINI_API_KEY"]
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json",
                             "responseSchema": schema},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.loads(r.read())
            last_model = model
            return json.loads(out["candidates"][0]["content"]["parts"][0]["text"])
        except (urllib.error.HTTPError, urllib.error.URLError, OSError, KeyError) as e:
            code = getattr(e, "code", None)
            if attempt == 3 or code in (400, 401, 403):
                raise
            time.sleep(3 * 2 ** attempt)
