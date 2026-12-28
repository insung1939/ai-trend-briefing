"""여러 공개 출처에서 최근 AI 소식을 모은다. API 키가 필요 없다."""
import concurrent.futures as cf
import datetime as dt
import email.utils
import gzip
import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

KST = dt.timezone(dt.timedelta(hours=9))
# 이름: (주소, 종류). 종류는 official(만든 회사), community(커뮤니티), news(언론)
FEEDS = {
    "OpenAI": ("https://openai.com/news/rss.xml", "official"),
    "Google AI": ("https://blog.google/technology/ai/rss/", "official"),
    "Google DeepMind": ("https://deepmind.google/blog/rss.xml", "official"),
    "Hugging Face": ("https://huggingface.co/blog/feed.xml", "official"),
    "Simon Willison": ("https://simonwillison.net/atom/everything/", "community"),
    "GeekNews": ("https://news.hada.io/rss/news", "community"),
    "TechCrunch": ("https://techcrunch.com/category/artificial-intelligence/feed/", "news"),
    "The Verge": ("https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "news"),
    "Ars Technica": ("https://arstechnica.com/ai/feed/", "news"),
    "AI타임스": ("https://www.aitimes.com/rss/allArticle.xml", "news"),
}
AI = re.compile(
    r"\b(ai|llms?|gpt|openai|chatgpt|codex|claude|anthropic|gemini|deepmind|deepseek|qwen|kimi|mistral|llama|"
    r"agents?|agentic|mcp|a2a|rag|hugging ?face|copilot|cursor|diffusion)\b|"
    r"인공지능|에이전트|클로드|제미나이|챗GPT|딥시크|생성형|오픈AI|앤트로픽|모델", re.I)


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ai-trend-briefing)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000)
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw  # 요청하지 않아도 압축해 보내는 곳이 있다


def parse_time(s):
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (ValueError, TypeError):
        try:
            d = dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=KST)  # 시간대가 없는 국내 매체


def clean(s, n=300):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()[:n]


def parse_feed(raw, name, kind, since, until=None):
    out = []
    for node in ET.fromstring(raw).iter():
        if node.tag.split("}")[-1] not in ("item", "entry"):
            continue
        v = {}
        for c in node:
            v.setdefault(c.tag.split("}")[-1], (c.text or "").strip() or c.get("href", ""))
        t = parse_time(v.get("pubDate") or v.get("published") or v.get("updated") or v.get("date"))
        title = clean(v.get("title"))
        desc = clean(v.get("description") or v.get("summary") or v.get("content"), 700)
        if t and t >= since and (until is None or t <= until) and AI.search(f"{title} {desc}"):
            out.append(dict(source=name, kind=kind, title=title, url=v.get("link", ""),
                            time=t.isoformat(), points=0, desc=desc))
    return out


def anthropic(since, until=None):
    """RSS가 없어 뉴스 목록 페이지에서 제목과 날짜를 읽는다."""
    page = get("https://www.anthropic.com/news").decode("utf-8", "replace")
    marks = list(re.finditer(r"<time[^>]*>([A-Z][a-z]{2} \d{1,2}, \d{4})</time>", page))
    topics = set(re.findall(r'<p[^>]*><a [^>]*href="(/[^"#]+)"', page)) | {"/news/safeguards", "/news/security"}  # 글이 아니라 분류 페이지로 가는 링크
    out, seen = [], set()
    for i, m in enumerate(marks):
        before = page[marks[i - 1].end() if i else max(0, m.start() - 3000):m.start()]
        after = page[m.end():marks[i + 1].start() if i + 1 < len(marks) else m.end() + 3000]
        # 목록은 링크가 날짜 앞에, 카드는 뒤에 있다. 링크가 날짜를 감싸고 있으면 앞의 것이 맞다
        wraps = before.rfind("<a ") > before.rfind("</a>")
        hrefs = re.findall(r'<a [^>]*href="(/[^"#]+)"', before if wraps else after)
        hrefs = [h for h in hrefs if h not in topics]
        href = (hrefs[-1] if wraps else hrefs[0]) if hrefs else ""
        head = re.search(r"<h[1-4][^>]*>(.*?)</h[1-4]>", after, re.S)
        title = clean(head[1] if head and not wraps else after.split("</a>")[0], 160)
        # 날짜만 있어 하루의 끝으로 본다
        t = dt.datetime.strptime(m[1], "%b %d, %Y").replace(hour=23, minute=59, tzinfo=dt.timezone.utc)
        late = until is not None and t.date() > until.astimezone(dt.timezone.utc).date()  # 날짜만 있어(미국 기준) 그날 글은 모두 넣는다
        if href and title and t >= since and not late and href not in seen:
            seen.add(href)
            out.append(dict(source="Anthropic", kind="official", title=title, url="https://www.anthropic.com" + href,
                            time=t.isoformat(), points=0, desc=""))
    return out


def hacker_news(since, until=None):
    q = urllib.parse.urlencode({"tags": "story", "hitsPerPage": 1000,
                                "numericFilters": f"created_at_i>{int(since.timestamp())},points>20"
                                + (f",created_at_i<{int(until.timestamp())}" if until else "")})
    hits = json.loads(get("https://hn.algolia.com/api/v1/search_by_date?" + q))["hits"]
    return [dict(source="Hacker News", kind="community", title=h["title"],
                 url=h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
                 time=h["created_at"], points=h["points"], desc=f"댓글 {h.get('num_comments') or 0}개")
            for h in hits if AI.search(h["title"])]


def github(period):
    """오늘 뜬 것(daily)과 요즘 많이 쓰이기 시작한 것(weekly)을 함께 본다."""
    page = get(f"https://github.com/trending?since={period}").decode("utf-8", "replace")
    now, out = dt.datetime.now(dt.timezone.utc).isoformat(), []
    for a in page.split('<article class="Box-row">')[1:]:
        m = re.search(r'<h2[^>]*>.*?href="/([^"]+)"', a, re.S)
        p = re.search(r'<p class="col-9[^>]*>(.*?)</p>', a, re.S)
        s = re.search(r"([\d,]+)\s+stars (?:today|this week)", a)
        desc = clean(p[1]) if p else ""
        if m and AI.search(re.sub(r"[/_-]", " ", m[1]) + " " + desc):
            out.append(dict(source=f"GitHub {period}", kind="github", title=m[1], url="https://github.com/" + m[1],
                            time=now, points=int(s[1].replace(",", "")) if s else 0, desc=desc))
    return out


def collect(hours=36, until=None):
    """(소식 목록, 출처별 상태)를 돌려준다. 한 출처가 실패해도 나머지로 계속한다.
    until을 주면 그 시각 직전 hours시간의 소식으로 과거 브리핑을 다시 만든다."""
    since = (until or dt.datetime.now(dt.timezone.utc)) - dt.timedelta(hours=hours)
    jobs = {n: (lambda n=n, u=u, k=k: parse_feed(get(u), n, k, since, until)) for n, (u, k) in FEEDS.items()}
    jobs |= {"Anthropic": lambda: anthropic(since, until), "Hacker News": lambda: hacker_news(since, until)}
    if until is None:  # GitHub 트렌딩은 지금 순위만 있어 과거 날짜에는 쓰지 않는다
        jobs |= {"GitHub daily": lambda: github("daily"), "GitHub weekly": lambda: github("weekly")}
    items, status = [], {}
    with cf.ThreadPoolExecutor(14) as ex:
        for name, fut in {n: ex.submit(j) for n, j in jobs.items()}.items():
            try:
                got = fut.result()
                items += got
                status[name] = len(got)
            except Exception as e:  # 출처 하나의 장애가 전체를 막지 않게 한다
                status[name] = f"실패: {type(e).__name__}"
    if until is not None:
        status |= {"GitHub daily": "과거 날짜라 건너뜀", "GitHub weekly": "과거 날짜라 건너뜀"}
    return items, status
