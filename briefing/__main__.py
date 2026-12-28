"""python -m briefing make | send | wait 07:17 | test-kakao
DATE=2026-12-21 python -m briefing make 로 과거 날짜의 브리핑을 다시 만든다 (카톡은 보내지 않음)."""
import datetime as dt
import json
import os
import pathlib
import sys
import time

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


def now():
    return dt.datetime.now(KST)


def scheduled():
    return os.environ.get("GITHUB_EVENT_NAME") == "schedule"


def sent_log():
    log = DATA / "sent.json"
    return load(log) if log.exists() else {}


def wait(clock):
    """GitHub 예약은 몇 시간씩 늦기도 해서 새벽에 걸어 두고, 일찍 시작되면 정해진 시각까지 기다린다."""
    left = (dt.datetime.combine(now().date(), dt.time.fromisoformat(clock), KST) - now()).total_seconds()
    if 0 < left <= 5.4 * 3600:  # 한 작업은 6시간까지만 돌 수 있다
        print(f"{clock}까지 {left / 60:.0f}분 기다립니다", flush=True)
        time.sleep(left)


def make_with_retry(day):
    """예약 실행에서 AI가 혼잡하면 8시 40분까지 10분마다 다시 해본다."""
    if scheduled() and not dt.time(5) <= now().time() < dt.time(18):  # 저녁 예약은 다음 날 아침을 위한 것이다
        print("아침이 아니라 만들지 않습니다")
        return
    make(day)
    while scheduled() and not (DATA / f"{day}.json").exists() and now().time() < dt.time(8, 45):
        time.sleep(600)
        make(day)


def make(day, backfill=False):
    path = DATA / f"{day}.json"
    if path.exists() and day in sent_log():  # 카톡과 웹페이지의 내용이 달라지지 않게 한다
        print(day, "이미 카톡으로 보낸 날이라 다시 만들지 않습니다")
        return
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
    """주인과 팀원에게 하루 한 번씩 보낸다. 실패한 사람만 다음 예약 때 다시 보낸다."""
    path = DATA / f"{day}.json"
    if not os.environ.get("KAKAO_REFRESH_TOKEN"):
        print("::notice::카카오 설정이 아직 없어 보내지 않았습니다")
        return
    if scheduled() and not dt.time(8) <= now().time() < dt.time(18):
        print("아침이 아니라 보내지 않습니다")
        return
    if not path.exists():
        sys.exit(f"{day} 소식이 없어 보내지 못했습니다")
    sent = sent_log()
    done = sent.get(day, {})
    if isinstance(done, str):  # 팀원 기록이 없던 때의 형식. 모두 보낸 것으로 본다
        print(day, "이미 보냈습니다")
        return
    text, url = kakao.message(day, load(path)["items"]), f"{SITE}#{day}"
    failed = []
    for who, token, slot in [("주인", None, None)] + [(f"팀원 {n}", t, (n, name)) for n, name, t in kakao.members()]:
        if who in done:
            print(who, "이미 보냈습니다")
            continue
        try:
            kakao.send(text, url, token, slot)
        except Exception as e:  # 한 명의 문제로 다른 사람이 못 받으면 안 된다
            failed.append(who)
            print(f"::warning::{who}에게 보내지 못했습니다 ({str(e)[:150]})")
            continue
        done[who] = now().isoformat(timespec="seconds")
        sent[day] = done
        save(DATA / "sent.json", sent)
        print(who, "발송 완료")
    if failed:
        sys.exit(f"보내지 못한 사람: {', '.join(failed)}")


if __name__ == "__main__":
    today = dt.datetime.now(KST).date().isoformat()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "make":
        day = (os.environ.get("DATE") or "").strip()
        if day and day > today:
            sys.exit(f"미래 날짜는 만들 수 없습니다: {day}")
        if day and day != today:
            make(day, backfill=True)
        else:
            make_with_retry(today)
    elif cmd == "send":
        send(today)
    elif cmd == "wait":
        wait(sys.argv[2])
    elif cmd == "test-kakao":
        kakao.send("AI 트렌드 브리핑 연결 시험입니다. 이 메시지가 보이면 성공이에요!", SITE)
        print("보냈습니다. 휴대폰 알림이 울렸는지 확인하세요")
    else:
        sys.exit(__doc__)
