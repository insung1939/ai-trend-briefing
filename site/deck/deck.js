// 발표 전에 바꿀 값
const RESULT = { popular: "", ai: "" };            // 평가 페이지(../check/)의 결과. 예: "8 / 21". 비어 있으면 검증 계획으로 표시한다
const COST = { miss: 20, read: 1 };                // 건당 분. 가정
const SAVE = { before: 30, after: 3, days: 20 };   // 분, 분, 일. before는 가정

const q = new URLSearchParams(location.search), preview = q.has("preview");  // preview: 발표자 화면 안의 작은 미리보기
const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
const slides = $$(".slide"), stage = $("#stage");
let n = 0, step = 0, data = null;
const votes = new Set();                           // 6장 즉석 투표. 저장하지 않으며 정식 평가 결과가 아니다
const last = (s) => Math.max(0, ...[...s.querySelectorAll("[data-in]")].map((e) => +e.dataset.in));

function show() {
  slides.forEach((s, i) => s.classList.toggle("on", i === n));
  slides[n].dataset.step = step;
  slides[n].querySelectorAll("[data-in]").forEach((e) => e.classList.toggle("in", +e.dataset.in <= step));
  const f = slides[n].querySelector("iframe[data-src]");
  if (f && !f.src) f.src = f.dataset.src;
  $("#bar").style.width = ((n + 1) / slides.length) * 100 + "%";
  $("#pos").textContent = `${n + 1} / ${slides.length}`;
  $("#dots").innerHTML = last(slides[n]) ? Array.from({ length: last(slides[n]) }, (_, i) => `<i class="${i < step ? "on" : ""}"></i>`).join("") : "";
  slides[n].querySelectorAll("[data-count]").forEach((e) => { const on = e.closest(".in"); if (on && !e.done) countUp(e); e.done = !!on; });
  if (!preview) { history.replaceState(null, "", location.search + "#" + (n + 1)); tell(); }
}
function countUp(e) {
  const to = +e.textContent, t0 = performance.now();
  if (!to || matchMedia("(prefers-reduced-motion:reduce)").matches || q.has("all")) return;
  const tick = (t) => { const p = Math.min(1, (t - t0) / 800); e.textContent = Math.round(to * (1 - (1 - p) ** 3)); if (p < 1) requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}
function next() { if (!$("#pop").hidden) return closePop(); if (step < last(slides[n])) step++; else if (n < slides.length - 1) { n++; step = 0; } show(); }
function prev() { if (!$("#pop").hidden) return closePop(); if (step > 0) step--; else if (n > 0) { n--; step = last(slides[n]); } show(); }
function fit() { stage.style.transform = `translate(-50%,-50%) scale(${Math.min(innerWidth / 1280, innerHeight / 720)})`; }

function onKey(e) {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "Escape") return closePop();
  if (["Enter", " "].includes(e.key) && e.target.closest?.("button,[data-open]")) { if (e.target.tagName !== "BUTTON") { e.preventDefault(); e.target.click(); } return; }
  if (["ArrowRight", " ", "PageDown", "Enter"].includes(e.key)) { e.preventDefault(); next(); }
  else if (["ArrowLeft", "PageUp"].includes(e.key)) { e.preventDefault(); prev(); }
  else if (e.key.toLowerCase() === "f") document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
  else if (e.key.toLowerCase() === "p") open("presenter.html" + location.search, "presenter", "width=1200,height=760");
  else if (/^[1-7]$/.test(e.key)) { closePop(); n = e.key - 1; step = 0; show(); }
  else if (e.key === "Home") { closePop(); n = step = 0; show(); }
}
addEventListener("keydown", onKey);
// 데모 화면을 누른 뒤에도 방향키로 넘어가게 한다 (검색창에 글을 쓸 때는 제외)
$("iframe").addEventListener("load", (e) => e.target.contentWindow.addEventListener("keydown", (k) => {
  if (k.key.startsWith("Arrow") && k.target.tagName !== "INPUT") onKey(k);
}));
stage.addEventListener("click", (e) => {
  if (e.target.id === "pop" || e.target.id === "pop-x") return closePop();
  if (e.target.closest("#pop")) return;
  const vote = e.target.closest("[data-vote]"), pop = e.target.closest("[data-open]");
  if (vote) { const u = vote.dataset.vote; votes.has(u) ? votes.delete(u) : votes.add(u); vote.setAttribute("aria-pressed", votes.has(u)); vote.blur(); return tally(); }
  if (pop) { pop.blur(); return openPop(pop.dataset.open); }
  if (e.target.closest("input,label,.ballot")) return;
  e.clientX < innerWidth / 3 ? prev() : next();
});
$$("input[type=range]").forEach((i) => i.addEventListener("change", () => i.blur()));  // 놓은 뒤에는 방향키가 다시 장을 넘긴다
addEventListener("resize", fit);

$("#by").textContent = q.get("by") || "";          // 이름은 공개 저장소에 두지 않고 ?by=이름 으로 넣는다
const measured = RESULT.popular && RESULT.ai;
$("#stage-name").textContent = measured ? "검증 근거와 한계" : "검증 계획과 한계";
$("#miss").textContent = COST.miss; $("#read").textContent = COST.read;
function save(before) {
  $("#hours").textContent = +(((before - SAVE.after) * SAVE.days) / 60).toFixed(1);
  $("#calc").textContent = `하루 ${before}분 → ${SAVE.after}분, 월 ${SAVE.days}일 기준 추정`;
}
$("#before").value = SAVE.before; save(SAVE.before);
$("#before").addEventListener("input", (e) => save(+e.target.value));
function dial() {
  const v = +$("#dial").value, m = v * COST.read;
  $("#dial-n").textContent = v; $("#dial-t").textContent = m < 60 ? `${m}분` : `${Math.floor(m / 60)}시간 ${m % 60}분`;
}
$("#dial").addEventListener("input", dial); dial();

// ── 눌러서 여는 그날의 기록 ──
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const rows = (list) => `<ul class="rows">${list.map(([a, b, on]) => `<li class="${on ? "on" : ""}"><span>${esc(a)}</span><b>${esc(b)}</b></li>`).join("")}</ul>`;
const POP = {
  collect: (d) => {
    const by = {};  // GitHub 일간·주간은 한 곳으로 센다
    for (const [k, v] of Object.entries(d.status || {})) { const name = k.startsWith("GitHub") ? "GitHub" : k; by[name] = typeof v === "number" ? (+by[name] || 0) + v : by[name] ?? v; }
    const list = Object.entries(by).sort((a, b) => (+b[1] || 0) - (+a[1] || 0)), top = Math.max(1, +list[0]?.[1] || 0);
    return [`출처 ${list.length}곳에서 ${d.collected}건`, `<div class="bars">${list.map(([k, v]) => `<div><span>${esc(k)}</span><i style="width:${((+v || 0) / top) * 100}%"></i><b>${esc(v)}</b></div>`).join("")}</div>`];
  },
  score: (d) => [`${d.collected}건에서 후보 ${(d.candidates || []).length}건`, rows((d.candidates || []).slice(0, 8).map((c) => [c.title, c.heat, d.items.some((i) => i.url === c.url)])) + `<p>화제성 점수 상위 8건. 노란색은 AI가 최종으로 고른 소식</p>`],
  pick: (d) => ["AI가 고른 이유", `<dl>${d.items.map((i) => `<dt>${esc(i.title)}</dt><dd>${esc(i.reason)}</dd>`).join("")}</dl>`],
  write: (d) => ["원문에서 카톡 한 줄로", `<dl>${d.items.map((i) => `<dt>${esc(i.line)}</dt><dd>원문: ${esc(i.quote_what.length > 120 ? i.quote_what.slice(0, 120) + "…" : i.quote_what)}</dd>`).join("")}</dl>`],
  check: (d) => ["두 번 확인한다", rows([["프로그램: 숫자와 인용문이 원문에 있는가", "규칙"], ["AI: 뜻이 원문과 같은가", "AI"], ["이날 고쳐 쓰고 통과한 소식", `${d.items.filter((i) => i.retried).length}건`]])
    + `<h4>12월 29일 아침, 검수를 통과해 버린 문장</h4>` + rows([["AI가 실제로 읽은 것", "“JavaScript is not available”"], ["AI가 쓴 한 줄", "“앤스로픽 직원이 클로드 데스크톱에 트로이목마를 넣었어요”"], ["고친 방법", "읽을 수 없는 글은 쓰지 않는다", true]])],
  send: (d) => { const s = d.sent, t = (x) => String(x).slice(11, 16); return ["카톡 발송 기록", s ? rows(typeof s === "string" ? [["본인", t(s)]] : Object.entries(s).map(([k, v]) => [k === "주인" ? "본인" : k, t(v)])) + "<p>한 사람에게 하루 한 번. 실패한 사람만 다시 보낸다</p>" : "<p>이날은 발송 기록이 없다</p>"]; },
};
function openPop(k) { if (!data) return; const [h, b] = POP[k](data); $("#pop-h").textContent = h; $("#pop-b").innerHTML = b; $("#pop").hidden = false; }
function closePop() { $("#pop").hidden = true; }

// ── 6장 즉석 투표 ──
const mix = (s) => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
let blind = [];
function tally() {
  for (const [who, id, res] of [["popular", "pop", RESULT.popular], ["ai", "ai", RESULT.ai]]) {
    const mine = blind.filter((x) => x.by.includes(who));
    $("#l-" + id).textContent = votes.size ? "방금 고른 것" : "“네”라고 답한 소식";
    $("#r-" + id).textContent = votes.size ? `${mine.filter((x) => votes.has(x.url)).length} / ${mine.length}` : res || "기록 중";
  }
}

// ── 발표자 화면(P)과 연결 ──
const bus = "BroadcastChannel" in window ? new BroadcastChannel("ai-briefing-deck") : null;
function tell() { bus?.postMessage({ n, step, max: last(slides[n]), total: slides.length }); }
if (bus && !preview) bus.onmessage = (e) => { if (e.data.cmd === "next") next(); if (e.data.cmd === "prev") prev(); if (e.data.cmd === "hello") tell(); };
window.deckGo = (a, b) => { n = a; step = b; show(); };

const fill = (sel, list) => $$(sel).forEach((ol) => ol.replaceChildren(...list.map((t) => Object.assign(document.createElement("li"), { textContent: t }))));
(async () => {
  const get = (p) => fetch("../data/" + p).then((r) => r.json());
  const days = await get("index.json");
  const day = q.get("day") || days[0], d = await get(day + ".json");
  const log = await get("sent.json").catch(() => ({}));
  data = { ...d, sent: log[day] };
  const [, m, dd] = day.split("-");
  $$("[data-day]").forEach((e) => (e.textContent = `${+m}월 ${+dd}일`));
  const picked = (who, spare) => (d.blind || []).filter((x) => x.by.includes(who)).map((x) => x.text + (x.by.length > 1 ? "\u0000" : "")).concat(d.blind?.length ? [] : spare);
  fill("[data-lines]", d.items.map((x, i) => `${i + 1}. ${x.line}`));
  fill("[data-ai]", picked("ai", d.items.map((x) => x.title))); fill("[data-pop]", picked("popular", (d.popular || []).map((x) => x.title)));
  $$(".vs li").forEach((li) => { if (li.textContent.endsWith("\u0000")) { li.textContent = li.textContent.slice(0, -1); li.append(" ", Object.assign(document.createElement("small"), { textContent: "(양쪽 모두)" })); } });
  if (d.collected) { $$('[data-n="collected"]').forEach((e) => (e.textContent = d.collected)); $("#dial").max = d.collected; $("#dial").value = d.collected; dial(); }
  blind = d.blind?.length ? d.blind : [...d.items.map((x) => ({ text: x.title, url: x.url, by: ["ai"] })), ...(d.popular || []).map((x) => ({ text: x.title, url: x.url, by: ["popular"] }))];
  $("#ballot").innerHTML = [...blind].sort((a, b) => mix(day + a.url) - mix(day + b.url)).map((x) => `<button data-vote="${esc(x.url)}" aria-pressed="false"><span>${esc(x.text)}</span></button>`).join("");
})();

n = Math.min(slides.length, Math.max(1, parseInt(location.hash.slice(1)) || 1)) - 1;
if (q.has("all")) { step = 9; slides.forEach((s) => (s.dataset.step = 9)); }  // 확인용·PDF용: 모든 단계를 한 번에
tally(); fit(); show();
