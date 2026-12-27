const I={doc:'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',chip:'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4',table:'M4 5h16v14H4zM4 10h16M4 15h16M10 5v14',mic:'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3',chat:'M4 5h16v11H10l-5 4v-4H4z',img:'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15 9h.01',ok:'M4 12l5 5L20 6',lap:'M5 5h14v10H5zM2 19h20',code:'M8 7l-5 5 5 5M16 7l5 5-5 5',find:'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l5 5'};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const link = u => /^https?:\/\//.test(u) ? esc(u) : '#';
const ic = n => `<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="${I[n] || I.doc}"/></svg>`;
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)) || {}; } catch { return {}; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 저장이 막힌 브라우저 */ } },
};
const CATS = ['전체', 'LLM', '오픈소스', '뜨는 툴', '활용·이슈', '나중에 공부'];
const label = d => { const t = new Date(d + 'T00:00:00'); return `${t.getMonth() + 1}/${t.getDate()} ${'일월화수목금토'[t.getDay()]}`; };
let all = [], days = [], day = '', cat = '전체', study = store.get('study'), useful = store.get('useful');

const visual = x => x.bars
  ? `<div class="fig bars">${x.bars.rows.map(([n, v]) => `<div>${esc(n)}<span><i style="width:${+v / Math.max(...x.bars.rows.map(r => +r[1])) * 100}%"></i></span><b>${esc(v)}</b></div>`).join('')}<small>${esc(x.bars.unit)}</small></div>`
  : `<div class="fig flow">${(x.flow || []).map(f => `<div><span class="ic">${ic(f.icon)}</span>${esc(f.label)}</div>`).join('<i aria-hidden="true">→</i>')}</div>`;
const card = (x, open, withDay) => `<details ${open ? 'open' : ''}><summary><div><small>${withDay ? label(x.day) + ' · ' : ''}${esc(x.category)}</small><h3>${esc(x.title)}</h3></div>
<svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9l7 7 7-7"/></svg></summary>${visual(x)}
<dl><dt>이게 뭐야?</dt><dd>${esc(x.what)}</dd><dt>어떻게 써?</dt><dd>${esc(x.how)}</dd><dt>어디에 써?</dt><dd>${esc(x.where)}</dd></dl>
<div class="end"><button data-act="useful" data-id="${esc(x.url)}" aria-pressed="${!!useful[x.url]}">${useful[x.url] ? '유용해요 ✓' : '유용해요'}</button>
<button data-act="study" data-id="${esc(x.url)}" aria-pressed="${!!study[x.url]}">${study[x.url] ? '저장됨 ✓' : '나중에 공부'}</button>
<a href="${link(x.url)}" target="_blank" rel="noopener">원문 보기</a></div></details>`;

function draw() {
  const q = $('q').value.trim().toLowerCase(), wide = !!q || cat !== '전체';
  const r = all.filter(x => (wide || x.day === day)
    && (cat === '전체' || x.category === cat || (cat === '나중에 공부' && study[x.url]))
    && (!q || [x.title, x.line, x.what, x.how, x.where, x.source].join(' ').toLowerCase().includes(q)));
  $('cats').innerHTML = CATS.map(c => `<button data-cat="${c}" aria-pressed="${c === cat}">${c}</button>`).join('');
  $('days').innerHTML = days.map(d => `<button data-day="${d}" aria-pressed="${!wide && d === day}">${label(d)}</button>`).join('');
  $('head').textContent = wide ? `모든 날짜에서 ${r.length}개` : `${label(day)} 소식 ${r.length}개`;
  $('list').innerHTML = r.map((x, i) => card(x, i === 0, wide)).join('') || '<p class="none">아직 해당하는 소식이 없습니다.</p>';
}
function openDay(d) { day = days.includes(d) ? d : days[0]; cat = '전체'; $('q').value = ''; draw(); }

$('q').addEventListener('input', draw);
addEventListener('hashchange', () => openDay(location.hash.slice(1)));
$('app').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  const {cat: c, day: d, act, id} = b.dataset;
  if (c) { cat = c; draw(); document.querySelector(`[data-cat="${c}"]`).focus(); }
  if (d) { history.replaceState(null, '', '#' + d); openDay(d); document.querySelector(`[data-day="${d}"]`).focus(); }
  if (act) {
    const box = act === 'study' ? study : useful;
    if (box[id]) delete box[id]; else box[id] = new Date().toISOString();
    store.set(act, box);
    b.setAttribute('aria-pressed', !!box[id]);
    b.textContent = act === 'study' ? (box[id] ? '저장됨 ✓' : '나중에 공부') : (box[id] ? '유용해요 ✓' : '유용해요');
  }
});
(async () => {
  try {
    const read = async f => { const r = await fetch(`data/${f}.json`, {cache: 'no-cache'}); if (!r.ok) throw new Error(f); return r.json(); };
    days = await read('index');
    const got = await Promise.allSettled(days.map(read));  // 하루치가 깨져도 나머지는 보여준다
    all = got.flatMap((g, i) => g.status === 'fulfilled' ? g.value.items.map(x => ({...x, day: days[i]})) : []);
    openDay(location.hash.slice(1));
  } catch {
    $('list').innerHTML = '<p class="none">소식을 불러오지 못했습니다. 잠시 뒤 다시 열어주세요.</p>';
  }
})();
