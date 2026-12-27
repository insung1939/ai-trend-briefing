# AI 트렌드 브리핑

매일 아침 AI 소식을 모아 **3개만** 골라 카카오톡으로 보내고, 웹페이지에서 "이게 뭐야 / 어떻게 써 / 어디에 써"를 보여줍니다.

웹페이지: https://insung1939.github.io/ai-trend-briefing/

## 흐름 (한국 시간)
| 시각 | 단계 | AI 사용 |
|---|---|---|
| 07:17 | 13개 출처 수집 → 중복 제거 → 화제성 점수로 후보 선정 | 없음 |
| | 후보 중 3개 고르기 | Gemini |
| | 원문을 읽고 요약 | Gemini |
| | 숫자와 근거 문장이 원문에 있는지 검사 | 없음 |
| | 요약의 뜻이 원문과 맞는지 검수. 탈락하면 다음 후보 | Gemini |
| | `data/날짜.json` 저장, 웹페이지 배포 | 없음 |
| 08:47 | 카카오톡 "나에게 보내기" (하루 한 번) | 없음 |

GitHub 예약 실행은 늦어질 수 있어 도착 시각은 9시 전후입니다. 실패하면 08:07과 08:47에 다시 만들고, 08:47 발송이 빠지면 09:17에 보냅니다. 같은 날 두 번 보내지 않습니다.
Gemini가 혼잡하면 예비 모델로 바꿔 시도합니다. 답한 모델은 데이터의 `models`에 남깁니다.

## 설정
```bash
python3 setup_keys.py gemini   # https://aistudio.google.com/apikey 에서 만든 키
python3 setup_keys.py kakao    # 카카오 개발자 앱의 REST API 키와 클라이언트 시크릿
```
키는 GitHub Secrets에만 저장됩니다. 코드와 데이터에는 공개된 뉴스만 둡니다.

## 확인
```bash
python3 -m unittest discover -s tests && node tests/search.test.js
```
`data/날짜.json`의 `popular`는 같은 날의 단순 인기순 3개입니다. AI가 고른 3개와 비교하는 데 씁니다. https://insung1939.github.io/ai-trend-briefing/check/ 에서 누가 고른 것인지 모르는 채로 평가합니다.

검색은 한글과 영어 이름을 같은 말로 봅니다. 묶음은 `site/search.js`에 있습니다.

발표자료: https://insung1939.github.io/ai-trend-briefing/deck/
