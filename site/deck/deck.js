// 발표 전에 바꿀 값. 비율은 써본 기록이 쌓이면 "20 / 30"처럼 적는다
const RESULT = { popular: "측정 중", ai: "측정 중" };
const SAVE = { before: 30, after: 3, days: 20 };   // 분, 분, 일 (before는 가정)

const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
const slides = $$(".slide"), stage = $("#stage");
let n = 0, step = 0;
const last = (s) => Math.max(0, ...[...s.querySelectorAll("[data-in]")].map((e) => +e.dataset.in));

function show() {
  slides.forEach((s, i) => s.classList.toggle("on", i === n));
  slides[n].querySelectorAll("[data-in]").forEach((e) => e.classList.toggle("in", +e.dataset.in <= step));
  const f = slides[n].querySelector("iframe[data-src]");
  if (f && !f.src) f.src = f.dataset.src;
  $("#bar").style.width = ((n + 1) / slides.length) * 100 + "%";
  $("#pos").textContent = `${n + 1} / ${slides.length}`;
  history.replaceState(null, "", location.search + "#" + (n + 1));
}
function next() { if (step < last(slides[n])) step++; else if (n < slides.length - 1) { n++; step = 0; } show(); }
function prev() { if (step > 0) step--; else if (n > 0) { n--; step = last(slides[n]); } show(); }
function fit() { stage.style.transform = `translate(-50%,-50%) scale(${Math.min(innerWidth / 1280, innerHeight / 720)})`; }

function onKey(e) {
  if (["ArrowRight", " ", "PageDown", "Enter"].includes(e.key)) { e.preventDefault(); next(); }
  else if (["ArrowLeft", "PageUp"].includes(e.key)) { e.preventDefault(); prev(); }
  else if (e.key.toLowerCase() === "f") document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
}
addEventListener("keydown", onKey);
// 데모 화면을 누른 뒤에도 방향키로 넘어가게 한다 (검색창에 글을 쓸 때는 제외)
$("iframe").addEventListener("load", (e) => e.target.contentWindow.addEventListener("keydown", (k) => {
  if (k.key.startsWith("Arrow") && k.target.tagName !== "INPUT") onKey(k);
}));
stage.addEventListener("click", (e) => (e.clientX < innerWidth / 3 ? prev() : next()));
addEventListener("resize", fit);

const q = new URLSearchParams(location.search);
$("#by").textContent = q.get("by") || "";          // 이름은 공개 저장소에 두지 않고 ?by=이름 으로 넣는다
$("#r-pop").textContent = RESULT.popular; $("#r-ai").textContent = RESULT.ai;
$("#hours").textContent = ((SAVE.before - SAVE.after) * SAVE.days) / 60;
$("#calc").textContent = `하루 ${SAVE.before}분 → ${SAVE.after}분, 월 ${SAVE.days}일 기준`;

const fill = (sel, list) => $$(sel).forEach((ol) => ol.replaceChildren(...list.map((t) => Object.assign(document.createElement("li"), { textContent: t }))));
(async () => {
  const get = (p) => fetch("../data/" + p).then((r) => r.json());
  const days = await get("index.json");
  const day = q.get("day") || days[0], d = await get(day + ".json");
  const [, m, dd] = day.split("-");
  $$("[data-day]").forEach((e) => (e.textContent = `${+m}월 ${+dd}일`));
  fill("[data-lines]", d.items.map((i) => i.line)); fill("[data-ai]", d.items.map((i) => i.title));
  fill("[data-pop]", (d.popular || []).map((i) => i.title));
  if (d.collected) { $('[data-n="collected"]').textContent = d.collected; $('[data-n="cands"]').textContent = d.candidates.length; }
})();

n = Math.min(slides.length, Math.max(1, parseInt(location.hash.slice(1)) || 1)) - 1;
if (q.has("all")) step = 9;                          // 확인용: 모든 단계를 한 번에
fit(); show();
