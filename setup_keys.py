"""키를 GitHub 비밀 저장소에 넣는다. 입력한 값은 화면과 파일에 남기지 않는다.
사용: python3 setup_keys.py gemini | kakao
      python3 setup_keys.py member 자리번호(1~5) 이름   팀원 추가. 팀원이 직접 카카오 로그인한다
      python3 setup_keys.py remove 자리번호            팀원 빼기"""
import getpass
import http.server
import os
import secrets
import subprocess
import sys
import urllib.parse
import webbrowser

from briefing import kakao

REPO = "insung1939/ai-trend-briefing"
REDIRECT = "http://localhost:8765/callback"


def store(name, value):
    subprocess.run(["gh", "secret", "set", name, "-R", REPO], input=value, text=True, check=True, capture_output=True)
    print("저장했습니다:", name)


def ask(label):
    v = getpass.getpass(f"{label} (입력해도 화면에 보이지 않습니다): ").strip()
    return v or sys.exit("값이 비어 있어 멈췄습니다")


def login(rest_key, prompt=None):
    """브라우저로 카카오 로그인을 열고 인가 코드를 받는다."""
    state, got = secrets.token_urlsafe(16), {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if q.get("state") == state:
                got.update(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>끝났습니다. 터미널로 돌아가세요.</h2>".encode())

        def log_message(self, *a):  # 인가 코드가 화면에 남지 않게 한다
            pass

    url = "https://kauth.kakao.com/oauth/authorize?" + urllib.parse.urlencode(
        dict(client_id=rest_key, redirect_uri=REDIRECT, response_type="code", scope="talk_message", state=state,
             **({"prompt": prompt} if prompt else {})))
    with http.server.HTTPServer(("localhost", 8765), Handler) as srv:
        print("브라우저에서 카카오 로그인 후 '카카오톡 메시지 전송'에 동의하세요")
        webbrowser.open(url)
        while not got:
            srv.handle_request()
    return got.get("code") or sys.exit(f"로그인 실패: {got.get('error_description', got)}")


def authorize(key, secret, prompt=None):
    """카카오 로그인 후 갱신 토큰 응답을 돌려준다. prompt=login 이면 이미 로그인된 계정도 다시 묻는다."""
    res = kakao.post("https://kauth.kakao.com/oauth/token", dict(
        grant_type="authorization_code", client_id=key, client_secret=secret, redirect_uri=REDIRECT, code=login(key, prompt)))
    if "talk_message" not in res.get("scope", ""):
        sys.exit("로그인은 됐지만 '카카오톡 메시지 전송'에 동의하지 않았습니다. 다시 실행해 동의 화면에서 이 항목을 체크하세요.\n"
                 "동의 화면에 이 항목이 아예 없었다면, 카카오 개발자 사이트 > 앱 > 멤버에서 이 사람을 Viewer로 추가한 뒤 다시 실행하세요")
    return res


def setup_member(slot, name):
    if slot not in {str(n) for n in range(1, kakao.SLOTS + 1)} or not name or ":" in name:
        sys.exit(__doc__)
    key, secret = ask("REST API 키"), ask("클라이언트 시크릿")
    print(f"{name}님 본인의 카카오 계정으로 로그인해야 합니다. 브라우저에 다른 계정이 로그인되어 있으면 '다른 계정으로 로그인'을 누르세요")
    res = authorize(key, secret, prompt="login")
    store(f"KAKAO_MEMBER_{slot}", f"{name}:{res['refresh_token']}")
    os.environ.update(KAKAO_REST_API_KEY=key, KAKAO_CLIENT_SECRET=secret)
    kakao.send(f"{name}님, AI 트렌드 브리핑에 연결됐어요! 내일 아침 9시쯤부터 '나와의 채팅'으로 보내드려요.",
               "https://insung1939.github.io/ai-trend-briefing/", res["refresh_token"])
    print(f"{name}님에게 시험 메시지를 보냈습니다. {name}님의 '나와의 채팅'을 확인하세요")


def setup_kakao():
    key, secret = ask("REST API 키"), ask("클라이언트 시크릿")
    res = authorize(key, secret)
    store("KAKAO_REST_API_KEY", key)
    store("KAKAO_CLIENT_SECRET", secret)
    store("KAKAO_REFRESH_TOKEN", res["refresh_token"])
    os.environ.update(KAKAO_REST_API_KEY=key, KAKAO_CLIENT_SECRET=secret, KAKAO_REFRESH_TOKEN=res["refresh_token"])
    kakao.send("AI 트렌드 브리핑 연결 시험입니다. 이 메시지가 보이면 성공이에요!", "https://insung1939.github.io/ai-trend-briefing/")
    print("시험 메시지를 보냈습니다. 휴대폰 알림이 울렸는지 확인하세요")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "gemini":
        store("GEMINI_API_KEY", ask("Gemini API 키"))
    elif what == "kakao":
        setup_kakao()
    elif what == "member" and len(sys.argv) == 4:
        setup_member(sys.argv[2], sys.argv[3])
    elif what == "remove" and len(sys.argv) == 3 and sys.argv[2] in {str(n) for n in range(1, kakao.SLOTS + 1)}:
        subprocess.run(["gh", "secret", "delete", f"KAKAO_MEMBER_{sys.argv[2]}", "-R", REPO], check=True)
        print(f"{sys.argv[2]}번 자리의 팀원을 뺐습니다")
    else:
        sys.exit(__doc__)
