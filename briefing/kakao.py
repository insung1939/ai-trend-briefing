"""카카오톡 '나에게 보내기'."""
import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request

LIMIT = 200  # 텍스트 템플릿 최대 글자 수
SLOTS = 5  # 팀원 자리 수. 비밀값 KAKAO_MEMBER_1 ~ KAKAO_MEMBER_5 에 "이름:갱신토큰" 으로 저장한다


def post(url, data, token=None):
    h = {"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"카카오 오류 {e.code}: {e.read(300).decode('utf-8', 'replace')}") from None


def message(day, items):
    """200자를 넘으면 긴 줄부터 줄인다."""
    _, m, d = day.split("-")
    lines = [i["line"] for i in items]
    def build():
        return f"[{int(m)}/{int(d)}] 오늘의 AI {len(lines)}가지\n\n" + "\n\n".join(f"{n}. {x}" for n, x in enumerate(lines, 1))
    while len(build()) > LIMIT:
        i = max(range(len(lines)), key=lambda k: len(lines[k]))
        lines[i] = lines[i].rstrip("…")[:-1] + "…"
    return build()


def access_token(refresh=None, slot=None):
    """refresh를 주지 않으면 주인(KAKAO_REFRESH_TOKEN)의 것을 쓴다. slot은 팀원 자리 번호."""
    data = {"grant_type": "refresh_token", "client_id": os.environ["KAKAO_REST_API_KEY"],
            "refresh_token": refresh or os.environ["KAKAO_REFRESH_TOKEN"]}
    if os.environ.get("KAKAO_CLIENT_SECRET"):
        data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
    res = post("https://kauth.kakao.com/oauth/token", data)
    if res.get("refresh_token"):  # 만료가 한 달 안쪽일 때만 새 값이 온다
        save_refresh_token(res["refresh_token"], slot)
    return res["access_token"]


def save_refresh_token(token, slot=None):
    name = f"KAKAO_MEMBER_{slot[0]}" if slot else "KAKAO_REFRESH_TOKEN"
    value = f"{slot[1]}:{token}" if slot else token
    if os.environ.get("GH_PAT") and os.environ.get("GITHUB_REPOSITORY"):
        subprocess.run(["gh", "secret", "set", name, "-R", os.environ["GITHUB_REPOSITORY"]],
                       input=value, text=True, check=True, capture_output=True, env={**os.environ, "GH_TOKEN": os.environ["GH_PAT"]})
        print("카카오 갱신 토큰을 새로 저장했습니다:", slot[1] if slot else "주인")
    else:
        how = f"python3 setup_keys.py member {slot[0]} {slot[1]}" if slot else "python3 setup_keys.py kakao"
        print(f"::warning::{slot[1] if slot else '주인'}의 카카오 로그인이 한 달 안에 만료됩니다. 컴퓨터에서 {how} 를 다시 실행하세요")


def send(text, url, refresh=None, slot=None):
    link = {"web_url": url, "mobile_web_url": url}
    tpl = {"object_type": "text", "text": text, "link": link, "button_title": "자세히 보기"}
    res = post("https://kapi.kakao.com/v2/api/talk/memo/default/send",
               {"template_object": json.dumps(tpl, ensure_ascii=False)}, access_token(refresh, slot))
    if res.get("result_code") != 0:
        raise RuntimeError(f"카카오 발송 실패: {res}")


def members():
    """[(자리, 이름, 갱신토큰)]. 비어 있는 자리는 건너뛴다."""
    out = []
    for n in range(1, SLOTS + 1):
        v = os.environ.get(f"KAKAO_MEMBER_{n}", "").strip()
        if ":" in v:
            name, token = v.split(":", 1)
            out.append((n, name, token))
    return out


def send_members(text, url, log=print):
    """팀원에게 보낸다. 한 명이 실패해도 나머지에게는 보내고, 실패한 이름을 돌려준다."""
    failed = []
    for n, name, token in members():
        try:
            send(text, url, token, (n, name))
            log(f"팀원 발송 완료: {name}")
        except Exception as e:  # 팀원 한 명의 문제로 다른 사람이 못 받으면 안 된다
            failed.append(name)
            log(f"::warning::팀원 {name}에게 보내지 못했습니다 ({str(e)[:150]})")
    return failed
