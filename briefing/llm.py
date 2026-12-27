"""Gemini 호출. 무료 등급에서 쓸 수 있는 모델만 기본값으로 둔다."""
import json
import os
import time
import urllib.error
import urllib.request

MODELS = [m.strip() for m in (os.environ.get("GEMINI_MODELS") or "gemini-helium,gemini-4-hydrogen").split(",") if m.strip()]
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


class LLMError(RuntimeError):
    pass


def ask(system, prompt, schema):
    """schema 형식의 JSON을 돌려준다. 혼잡하면 잠시 뒤 다시 시도하고, 그래도 안 되면 다음 모델을 쓴다."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise LLMError("GEMINI_API_KEY가 없습니다")
    body = json.dumps({
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": schema}}},
    }).encode()
    last = "알 수 없음"
    for model in MODELS:
        for wait in (0, 20, 60):
            time.sleep(wait)
            req = urllib.request.Request(URL.format(model), data=body, headers={
                "Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    res = json.load(r)
                parts = res["candidates"][0]["content"]["parts"]
                return json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
            except urllib.error.HTTPError as e:
                last = f"{model} HTTP {e.code} {e.read(300).decode('utf-8', 'replace')}"
                if e.code not in (429, 500, 502, 503, 504):
                    break  # 다시 해도 같은 오류이므로 다음 모델로
            except (KeyError, IndexError, json.JSONDecodeError, OSError) as e:
                last = f"{model} {type(e).__name__}"
    raise LLMError(last)
