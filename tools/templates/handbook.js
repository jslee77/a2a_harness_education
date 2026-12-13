"use strict";
(() => {
  const all = (selector, root = document) => [...root.querySelectorAll(selector)];
  const said = document.getElementById("said");
  const SAVED = "report-team-handbook";
  // 시크릿 창 등 저장이 막힌 브라우저에서도 도장은 찍히고, 새로 고치면 사라진다.
  const load = () => { try { return JSON.parse(localStorage.getItem(SAVED)) || {}; } catch { return {}; } };
  const save = (value) => { try { localStorage.setItem(SAVED, JSON.stringify(value)); } catch { /* 저장이 막혀 있음 */ } };
  let state = { road: "claude", done: [], ...load() };

  function show() {
    document.body.dataset.road = state.road;
    all('input[name="road"]').forEach((input) => { input.checked = input.value === state.road; });
    all(".seal").forEach((seal) => seal.setAttribute("aria-pressed", String(state.done.includes(seal.dataset.key))));
    all("nav a[data-key]").forEach((link) => link.classList.toggle("done", state.done.includes(link.dataset.key)));
    all(".grid li").forEach((box) => {
      const keys = all(`#${box.dataset.chapter} .seal`).map((seal) => seal.dataset.key);
      const count = keys.filter((key) => state.done.includes(key)).length;
      box.classList.toggle("done", count === keys.length);
      box.querySelector("b").textContent = count === keys.length ? "통과" : count ? `${count}/${keys.length}` : "대기";
    });
  }
  function change(next) { state = { ...state, ...next }; save(state); show(); }

  all('input[name="road"]').forEach((input) => input.addEventListener("change", () => {
    // 길을 바꾸면 위쪽 길이가 달라지므로, 읽던 실습이 제자리에 있게 맞춘다.
    const reading = document.querySelector(".stitch.reading") || document.querySelector(".stitch");
    const before = reading.getBoundingClientRect().top;
    change({ road: input.value });
    window.scrollBy(0, reading.getBoundingClientRect().top - before);
  }));
  all(".seal").forEach((seal) => {
    const name = seal.closest(".stitch").querySelector("h2").textContent;
    seal.setAttribute("aria-label", `${name} 통과 도장`);
    seal.addEventListener("click", () => {
      const key = seal.dataset.key;
      change({ done: state.done.includes(key) ? state.done.filter((k) => k !== key) : [...state.done, key] });
    });
  });

  async function copy(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    const area = Object.assign(document.createElement("textarea"), { value: text });
    document.body.append(area); area.select();
    const ok = document.execCommand("copy"); area.remove();
    if (!ok) throw new Error("copy failed");
  }
  all(".copy").forEach((button) => button.addEventListener("click", async () => {
    const source = button.closest(".road.claude, .run, figure").querySelector("pre");
    try { await copy(source.textContent); button.textContent = "복사됨"; button.classList.add("did"); said.textContent = "복사했습니다"; }
    catch { button.textContent = "직접 선택하세요"; getSelection().selectAllChildren(source); }
    setTimeout(() => { button.textContent = "복사"; button.classList.remove("did"); }, 1600);
  }));

  const links = new Map(all("nav ol ol a").map((link) => [link.getAttribute("href").slice(1), link]));
  const watcher = new IntersectionObserver((entries) => entries.filter((e) => e.isIntersecting).forEach((entry) => {
    all(".reading").forEach((s) => s.classList.remove("reading")); entry.target.classList.add("reading");
    links.forEach((link) => link.removeAttribute("aria-current"));
    const link = links.get(entry.target.id);
    if (!link) return;
    link.setAttribute("aria-current", "true");
    const nav = link.closest("nav");
    if (nav.scrollHeight > nav.clientHeight) nav.scrollTop = link.offsetTop - nav.clientHeight / 2;
  }), { rootMargin: "-20% 0px -70% 0px" });
  all(".stitch").forEach((section) => watcher.observe(section));
  if (window.matchMedia("(max-width: 62rem)").matches) document.querySelector(".toc").open = false;
  show();
})();
