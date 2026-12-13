"use strict";
(() => {
  // 인쇄(?print-pdf)에서는 클릭으로 나타나는 것을 모두 보여 준 한 장으로 만든다.
  Reveal.initialize({
    width: 1920, height: 1080, margin: 0, minScale: 0.1, maxScale: 3, center: false, hash: true,
    controls: false, progress: false, transition: "none", pdfSeparateFragments: false,
    plugins: [RevealNotes],
  });

  const shown = (seconds) => `${seconds < 0 ? "+" : ""}${Math.floor(Math.abs(seconds) / 60)}:${String(Math.abs(seconds) % 60).padStart(2, "0")}`;
  const clocks = new Map();   // 타이머 단추 → { left, tick }
  function toggle(button) {
    const clock = clocks.get(button) || { left: Number(button.dataset.minutes) * 60, tick: null };
    const say = (text) => { button.querySelector("span").textContent = text; };
    const draw = (left) => {
      button.querySelector("b").textContent = shown(left);
      button.classList.toggle("soon", left <= 60);
    };
    if (clock.tick) {
      clearInterval(clock.tick); clocks.set(button, { ...clock, tick: null }); say("멈춤. 누르면 계속"); return;
    }
    say("진행 중");
    const end = Date.now() + clock.left * 1000;
    const tick = setInterval(() => {
      const left = Math.round((end - Date.now()) / 1000);
      clocks.set(button, { left, tick }); draw(left);
    }, 250);
    clocks.set(button, { ...clock, tick });
  }
  document.querySelectorAll(".timer").forEach((button) => button.addEventListener("click", () => { toggle(button); button.blur(); }));
  Reveal.addKeyBinding({ keyCode: 84, key: "T", description: "타이머 시작 또는 멈춤" }, () => {
    const button = Reveal.getCurrentSlide().querySelector(".timer");
    if (button) toggle(button);
  });
})();
