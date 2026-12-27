"""Gemini 호출. 무료 등급에서 쓸 수 있는 모델만 기본값으로 둔다."""
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT = "gemini-helium,gemini-3.6-flash,gemini-3.5-flash,gemini-3.5-flash-lite"
MODELS = [m.strip() for m in (os.environ.get("GEMINI_MODELS") or DEFAULT).split(",") if m.strip()]
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


used = []  # 실제로 답한 모델. 결과 파일에 남긴다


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
    for wait in (0, 30, 90):  # 좋은 모델부터 차례로, 모두 혼잡하면 쉬었다가 다시
        time.sleep(wait)
        for model in list(MODELS):
            req = urllib.request.Request(URL.format(model), data=body, headers={
                "Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    res = json.load(r)
                parts = res["candidates"][0]["content"]["parts"]
                out = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
                used.append(model)
                return out
            except urllib.error.HTTPError as e:
                last = f"{model} HTTP {e.code} {e.read(300).decode('utf-8', 'replace')}"
            except (KeyError, IndexError, json.JSONDecodeError, OSError) as e:
                last = f"{model} {type(e).__name__}"
            print("다음 모델로:", " ".join(last.split())[:160], flush=True)
            if len(MODELS) > 1:  # 혼잡한 모델은 이번 실행 동안 맨 뒤로 보낸다
                MODELS.append(MODELS.pop(MODELS.index(model)))
    raise LLMError(last)
