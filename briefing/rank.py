"""중복을 합치고 화제성 점수를 매겨 후보를 추린다. AI를 쓰지 않는 단계다."""
import math
import re

ALIAS = {"클로드": "claude", "앤트로픽": "anthropic", "오픈ai": "openai", "챗gpt": "chatgpt", "제미나이": "gemini",
         "구글": "google", "딥시크": "deepseek", "미스트랄": "mistral", "큐원": "qwen", "코덱스": "codex",
         "메타": "meta", "애플": "apple", "엔비디아": "nvidia", "노트북": "laptop", "오퍼스": "opus", "소넷": "sonnet"}
STOP = set("the a an of to in on for and or is are with how what why your you ai llm llms new from by it its at as be "
           "using use that this can we i my hn ask show model models agent agents code open source".split())
QUOTA = {"community": 7, "github": 6, "official": 5, "news": 6}  # 후보 최대 24개
PER_SOURCE = 4  # 한 출처가 후보를 독차지하지 않게 한다


def norm_url(u):
    return re.sub(r"[?&](utm_[^&]+|ref=[^&]+)", "", u).split("#")[0].rstrip("/").lower()


def tokens(title):
    t = title.lower()
    for k, v in ALIAS.items():
        t = t.replace(k, f" {v} ")
    return {w for w in re.findall(r"[a-z]+|\d+(?:\.\d+)?|[가-힣]{2,}", t) if w not in STOP and (len(w) > 1 or w.isdigit())}


def same_story(a, b):
    """제목의 핵심 단어가 3개 이상이면서 짧은 쪽의 절반 이상 겹치면 같은 소식으로 본다."""
    if not a or not b:
        return False
    n = len(a & b)
    return n >= 3 and n / min(len(a), len(b)) >= 0.5


def cluster(items):
    groups = []
    for x in sorted(items, key=lambda x: -x["points"]):
        tok, url = tokens(x["title"]), norm_url(x["url"])
        for g in groups:
            if url in g["urls"] or (x["kind"] != "github" and g["lead"]["kind"] != "github" and same_story(tok, g["tok"])):
                g["items"].append(x)
                g["urls"].add(url)
                break
        else:
            groups.append(dict(lead=x, items=[x], urls={url}, tok=tok))
    return groups


def score(items):
    """화제성 0~100: 출처 안에서의 상대 점수 + 여러 출처에 함께 나온 정도 + 공식 발표 여부"""
    top = {}
    for x in items:
        top[x["source"]] = max(top.get(x["source"], 0), x["points"])
    ranked = []
    for g in cluster(items):
        rel = max((math.log1p(x["points"]) / math.log1p(top[x["source"]]) if top[x["source"]] else 0) for x in g["items"])
        sources = sorted({x["source"].split(" ")[0] if x["kind"] == "github" else x["source"] for x in g["items"]})
        official = any(x["kind"] == "official" for x in g["items"])
        heat = min(100, round(60 * rel + 20 * min(len(sources) - 1, 2) + 20 * official))
        lead = next((x for x in g["items"] if x["kind"] == "official"), g["lead"])  # 원문은 공식 발표를 우선
        ranked.append({**lead, "heat": heat, "sources": sources, "points": max(x["points"] for x in g["items"])})
    # 같은 화제성이면 최신 소식을 먼저 둔다
    return sorted(sorted(ranked, key=lambda x: x["time"], reverse=True), key=lambda x: -x["heat"])


def candidates(items, seen_urls=(), seen_titles=()):
    """(후보, 단순 인기순 3개). 최근에 보낸 소식은 뺀다."""
    seen_urls, seen_tok = {norm_url(u) for u in seen_urls}, [tokens(t) for t in seen_titles]
    fresh = [x for x in score(items) if x["url"].startswith("http") and norm_url(x["url"]) not in seen_urls
             and not any(same_story(tokens(x["title"]), t) for t in seen_tok)]
    left, per, out = dict(QUOTA), {}, []
    for x in fresh:
        n = per.get(x["source"], 0)
        if left[x["kind"]] > 0 and n < PER_SOURCE:
            left[x["kind"]] -= 1
            per[x["source"]] = n + 1
            out.append(x)
    return out, fresh[:3]
