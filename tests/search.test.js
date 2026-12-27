const { matches } = require('../site/search.js'), assert = require('assert');
const yes = [['Claude Opus 5.6 공개', '클로드'], ['클로드 새 기능', 'claude'], ['클로드 새 기능', 'CLAUDE'], ['Claude Code', '클로'], ['Claude Opus 5.6', '클로드 오퍼스'],
  ['ChatGPT 음성', '챗지피티'], ['챗GPT 음성', 'chatgpt'], ['구글 제미나이 데모랩', 'google gemini'], ['Gemini Helium', '제미니'], ['싱킹머신즈 AI', 'thinking machines'],
  ['오픈 소스 도구', '오픈소스'], ['GPT-5.5 출시', 'gpt 5.5'], ['아무거나', ''], ['엔비디아NOCA', 'nvidia']];
const no = [['구글 제미나이', '클로드'], ['Claude Opus', '제미나이'], ['tax advice', '엑스ai'], ['items list', '마이크로소프트'], ['Claude 요금', '클로드 음성']];
yes.forEach(([t, q]) => assert(matches(t, q), `찾아야 함: ${q} → ${t}`));
no.forEach(([t, q]) => assert(!matches(t, q), `찾으면 안 됨: ${q} → ${t}`));
console.log(`검색 ${yes.length + no.length}개 통과`);
