"""python -m briefing make | send | test-kakao
DATE=2026-12-21 python -m briefing make 로 과거 날짜의 브리핑을 다시 만든다 (카톡은 보내지 않음)."""
import datetime as dt
import json
import os
import pathlib
import sys

from . import kakao, llm, rank, write
from .collect import KST, collect

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
RUN_AT = dt.time(7, 17)  # 매일 실행 시각. 과거 날짜는 이 시각까지의 소식으로 만든다
SITE = os.environ.get("SITE_URL", "https://insung1939.github.io/ai-trend-briefing/")


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def save(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def days():
    return sorted(DATA.glob("20??-??-??.json"), reverse=True)


def index():
    save(DATA / "index.json", [p.stem for p in days()])


def make(day, backfill=False):
    path = DATA / f"{day}.json"
    if path.exists() and load(path)["origin"] in ("auto", "backfill") and os.environ.get("FORCE") != "true":  # 손으로 만든 예시는 실제 결과로 바꾼다
        print(day, "이미 만들어져 있습니다")
        return
    if not os.environ.get("GEMINI_API_KEY"):
        print("::notice::GEMINI_API_KEY가 아직 없어 만들지 않았습니다")
        return
    recent = [i for p in [p for p in days() if p.stem < day][:7] for i in load(p)["items"]]  # 그날 이전에 보낸 소식만 뺀다
    until = dt.datetime.combine(dt.date.fromisoformat(day), RUN_AT, KST) if backfill else None
    items, status = collect(until=until)
    print("수집", len(items), status)
    cands, popular = rank.candidates(items, [i["url"] for i in recent], [i.get("original_title", i["title"]) for i in recent])
    if len(cands) < 3:
        sys.exit("후보가 3개보다 적습니다. 출처 상태를 확인하세요")
    last_try = backfill or dt.datetime.now(KST).time() >= dt.time(8, 40)
    try:
        three = write.make_three(cands)
    except llm.LLMError as e:
        if last_try:
            raise
        print(f"::warning::AI가 혼잡해 다음 예약 때 다시 만듭니다 ({str(e)[:120]})")
        return
    if len(three) < 3 and not last_try:
        print(f"::warning::{len(three)}개만 통과해 다음 예약 때 다시 만듭니다")
        return
    if not three:
        sys.exit("검사를 통과한 소식이 없습니다")
    try:
        pairs = write.blind(three, popular, cands)
    except llm.LLMError as e:  # 비교 자료가 없어도 브리핑은 나간다
        print(f"::warning::비교 자료를 만들지 못했습니다 ({str(e)[:120]})")
        pairs = []
    brief = lambda x: {k: x[k] for k in ("title", "url", "source", "sources", "heat", "points")}
    save(path, dict(date=day, origin="backfill" if backfill else "auto", made_at=dt.datetime.now(KST).isoformat(timespec="seconds"),
                    collected=len(items), models=sorted(set(llm.used)), status=status, items=three, blind=pairs,
                    popular=[brief(x) for x in popular], candidates=[brief(x) for x in cands]))
    index()
    print("완성", [i["title"] for i in three])


def send(day):
    path, log = DATA / f"{day}.json", DATA / "sent.json"
    if not os.environ.get("KAKAO_REFRESH_TOKEN"):
        print("::notice::카카오 설정이 아직 없어 보내지 않았습니다")
        return
    if not path.exists():
        sys.exit(f"{day} 소식이 없어 보내지 못했습니다")
    sent = load(log) if log.exists() else {}
    if day in sent:
        print(day, "이미 보냈습니다")
        return
    text, url = kakao.message(day, load(path)["items"]), f"{SITE}#{day}"
    kakao.send(text, url)  # 주인 발송은 예전과 같다. 실패하면 여기서 멈추고 다음 예약 때 다시 보낸다
    sent[day] = dt.datetime.now(KST).isoformat(timespec="seconds")
    save(log, sent)
    print("발송 완료")
    kakao.send_members(text, url)


if __name__ == "__main__":
    today = dt.datetime.now(KST).date().isoformat()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "make":
        day = (os.environ.get("DATE") or "").strip()
        if day and day > today:
            sys.exit(f"미래 날짜는 만들 수 없습니다: {day}")
        make(day or today, backfill=bool(day) and day != today)
    elif cmd == "send":
        send(today)
    elif cmd == "test-kakao":
        kakao.send("AI 트렌드 브리핑 연결 시험입니다. 이 메시지가 보이면 성공이에요!", SITE)
        print("보냈습니다. 휴대폰 알림이 울렸는지 확인하세요")
    else:
        sys.exit(__doc__)
