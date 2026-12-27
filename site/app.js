const I={doc:'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',chip:'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4',table:'M4 5h16v14H4zM4 10h16M4 15h16M10 5v14',mic:'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3',chat:'M4 5h16v11H10l-5 4v-4H4z',img:'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15 9h.01',ok:'M4 12l5 5L20 6',lap:'M5 5h14v10H5zM2 19h20',code:'M8 7l-5 5 5 5M16 7l5 5-5 5',find:'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l5 5'};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const link = u => /^https?:\/\//.test(u) ? esc(u) : '#';
const ic = n => `<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="${I[n] || I.doc}"/></svg>`;
const CATS = ['전체', 'LLM', '오픈소스', '뜨는 툴', '활용·이슈'];
const label = d => { const t = new Date(d + 'T00:00:00'); return `${t.getMonth() + 1}/${t.getDate()} ${'일월화수목금토'[t.getDay()]}`; };
const SPANS = [['day', '하루'], ['7', '7일'], ['30', '30일'], ['all', '전체'], ['pick', '날짜 지정']];
let all = [], days = [], day = '', cat = '전체', span = 'day';

const visual = x => x.bars
  ? `<div class="fig bars">${x.bars.rows.map(([n, v]) => `<div>${esc(n)}<span><i style="width:${+v / Math.max(...x.bars.rows.map(r => +r[1])) * 100}%"></i></span><b>${esc(v)}</b></div>`).join('')}<small>${esc(x.bars.unit)}</small></div>`
  : `<div class="fig flow">${(x.flow || []).map(f => `<div><span class="ic">${ic(f.icon)}</span>${esc(f.label)}</div>`).join('<i aria-hidden="true">→</i>')}</div>`;
const card = (x, open, withDay) => `<details ${open ? 'open' : ''}><summary><div><small>${withDay ? label(x.day) + ' · ' : ''}${esc(x.category)}</small><h3>${esc(x.title)}</h3></div>
<svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 9l7 7 7-7"/></svg></summary>${visual(x)}
<dl><dt>이게 뭐야?</dt><dd>${esc(x.what)}</dd><dt>어떻게 써?</dt><dd>${esc(x.how)}</dd><dt>어디에 써?</dt><dd>${esc(x.where)}</dd></dl>
<div class="end"><a href="${link(x.url)}" target="_blank" rel="noopener">원문 보기</a></div></details>`;

const shift = (d, n) => { const t = new Date(d + 'T00:00:00Z'); t.setUTCDate(t.getUTCDate() + n); return t.toISOString().slice(0, 10); };
// 하루 보기에서 검색하거나 분야를 고르면 모든 날짜에서 찾는다
function range(wide) {
  if (span === 'day') return wide ? [days.at(-1), days[0]] : [day, day];
  if (span === 'all') return [days.at(-1), days[0]];
  if (span === 'pick') return [$('from').value || days.at(-1), $('to').value || days[0]].sort();
  return [shift(days[0], 1 - span), days[0]];
}
const button = (key, value, text, on) => `<button data-${key}="${value}" aria-pressed="${on}">${text}</button>`;
function draw() {
  const q = $('q').value.trim(), wide = !!q || cat !== '전체' || span !== 'day', [from, to] = range(wide);
  const r = all.filter(x => x.day >= from && x.day <= to && (cat === '전체' || x.category === cat)
    && matches([x.title, x.line, x.what, x.how, x.where, x.source, x.original_title, ...(x.tags || [])].join(' '), q));
  $('cats').innerHTML = CATS.map(c => button('cat', c, c, c === cat)).join('');
  $('spans').innerHTML = SPANS.map(([k, t]) => button('span', k, t, k === span)).join('');
  $('days').hidden = span !== 'day'; $('pick').hidden = span !== 'pick';
  $('days').innerHTML = days.map(d => button('day', d, label(d), !wide && d === day)).join('');
  $('head').textContent = from === to ? `${label(from)} 소식 ${r.length}개` : `${label(from)} ~ ${label(to)} 소식 ${r.length}개`;
  $('list').innerHTML = r.map((x, i) => card(x, i === 0, wide)).join('') || '<p class="none">해당하는 소식이 없습니다. 기간을 넓히거나 다른 말로 찾아보세요.</p>';
}
function openDay(d) { day = days.includes(d) ? d : days[0]; cat = '전체'; span = 'day'; $('q').value = ''; draw(); }

['q', 'from', 'to'].forEach(id => $(id).addEventListener('input', draw));
addEventListener('hashchange', () => openDay(location.hash.slice(1)));
$('app').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  const [key, value] = Object.entries(b.dataset)[0];
  if (key === 'cat') cat = value;
  if (key === 'span') span = value;
  if (key === 'day') { history.replaceState(null, '', '#' + value); openDay(value); } else draw();
  document.querySelector(`[data-${key}="${value}"]`).focus();
});
(async () => {
  try {
    const read = async f => { const r = await fetch(`data/${f}.json`, {cache: 'no-cache'}); if (!r.ok) throw new Error(f); return r.json(); };
    days = await read('index');
    const got = await Promise.allSettled(days.map(read));  // 하루치가 깨져도 나머지는 보여준다
    all = got.flatMap((g, i) => g.status === 'fulfilled' ? g.value.items.map(x => ({...x, day: days[i]})) : []);
    ['from', 'to'].forEach(id => { $(id).min = days.at(-1); $(id).max = days[0]; });
    $('from').value = days.at(-1); $('to').value = days[0];
    openDay(location.hash.slice(1));
  } catch {
    $('list').innerHTML = '<p class="none">소식을 불러오지 못했습니다. 잠시 뒤 다시 열어주세요.</p>';
  }
})();
