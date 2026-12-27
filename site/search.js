// 한글과 영어 이름을 같은 말로 찾는다. 한 줄이 한 묶음이다.
const SAME = `claude 클로드
anthropic 앤트로픽 앤스로픽 엔트로픽
openai 오픈ai 오픈에이아이
chatgpt gpt 챗gpt 챗지피티 지피티 쳇gpt
gemini 제미나이 제미니
google 구글
deepmind 딥마인드
grok 그록
xai 엑스ai
musk 머스크
meta 메타
llama 라마
microsoft ms 마이크로소프트
copilot 코파일럿
github 깃허브 깃헙
nvidia 엔비디아
apple 애플
amazon aws 아마존
deepseek 딥시크
qwen 큐원 큐웬
kimi 키미
mistral 미스트랄
huggingface 허깅페이스
cursor 커서
codex 코덱스
perplexity 퍼플렉시티
midjourney 미드저니
opus 오퍼스
sonnet 소넷
haiku 하이쿠
thinkingmachines 싱킹머신즈 싱킹머신스 씽킹머신
agent 에이전트
opensource 오픈소스
llm 언어모델 대규모언어모델
api 에이피아이
mcp 엠씨피
rag 검색증강
voice 음성
image 이미지 그림
video 영상 비디오 동영상
coding code 코딩 코드
laptop 노트북
security 보안
robot 로봇
free 무료`.split('\n').map(l => l.split(' '));

const flat = s => String(s).toLowerCase().normalize('NFC').replace(/[^0-9a-z가-힣ㄱ-ㅎㅏ-ㅣ]+/g, '');
const words = s => ' ' + String(s).toLowerCase().normalize('NFC').replace(/([a-z])(?=[0-9가-힣])|([0-9가-힣])(?=[a-z])/g, '$1$2 ').replace(/[^0-9a-z가-힣]+/g, ' ') + ' ';

// 두 글자부터는 치는 도중에도 찾는다 (클로 → 클로드 → claude)
function variants(w) {
  const out = new Set([w]);
  if (w.length >= 2) SAME.forEach(g => { if (g.some(t => t === w || (w.length >= (/[a-z]/.test(w) ? 3 : 2) && t.startsWith(w)))) g.forEach(t => out.add(t)); });
  return [...out];
}
// 영어 동의어는 낱말의 시작에서만 맞춘다 (meta가 metadata 안에서 걸리는 것은 허용, xai가 다른 낱말 속에서 걸리는 것은 막는다)
function matches(text, query) {
  const f = flat(text), w = words(text), whole = flat(query);
  if (!whole) return true;
  const hit = (v, own) => /^[a-z]+$/.test(v) && !own ? w.includes(' ' + v) : f.includes(v);
  if (variants(whole).some(v => hit(v, v === whole))) return true;
  const parts = words(query).trim().split(/\s+/).filter(Boolean);
  return parts.length > 1 && parts.every(p => variants(p).some(v => hit(v, v === p)));
}
if (typeof module !== 'undefined') module.exports = { matches };
