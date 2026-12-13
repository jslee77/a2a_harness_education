"use strict";

const REFRESH = 1000;
const LANES = { lead: 1, "사람": 1, researcher: 2, writer: 3, reviewer: 4, rule_reviewer: 4 };
const NAMES = { lead: "팀장", "사람": "사람", researcher: "리서처", writer: "작성자", reviewer: "검수자", rule_reviewer: "규칙 검수자" };
const STATES = { SUBMITTED: "접수", WORKING: "진행", COMPLETED: "완료", FAILED: "중단", REJECTED: "거절", CANCELED: "취소" };
const SOURCES = { scripted: "대본 응답 (모델의 답이 아님)", recorded: "녹화된 모델 응답", live: "실제 모델 응답" };
const RED = ["완료", "승인", "반려", "중단"];
const $ = (id) => document.getElementById(id);

let wanted = null;   // 사용자가 고른 업무. null이면 늘 최신 업무를 따라간다
let drawn = { job: null, count: 0, stamps: "", report: "" };

// 화면에 넣는 글은 모두 textContent로만 넣는다 (문서 속 HTML이 실행되지 않게)
function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function openDetail(title, text, button) {
  document.querySelectorAll('[aria-pressed="true"]').forEach((b) => b.setAttribute("aria-pressed", "false"));
  if (button) button.setAttribute("aria-pressed", "true");
  $("detail-title").textContent = title;
  $("detail").textContent = text;
  $("detail").scrollTop = 0;
}

function pressable(className, label, title, text) {
  const button = make("button", className, label);
  button.type = "button";
  button.setAttribute("aria-pressed", "false");
  button.addEventListener("click", () => openDetail(title, text, button));
  return button;
}

function firstLine(text) {
  return (text || "").split("\n").map((l) => l.replace(/^[#*\s]+|[*\s]+$/g, "")).find((l) => l && !/^\[.*\]$/.test(l)) || "";
}

function move(direction, agent, label, summary, title, text) {
  const box = make("div", `move ${direction}`);
  const button = pressable("", label, title, text);
  button.append(make("span", "summary", `: ${summary}`));   // 좁은 화면에서는 요약을 숨긴다
  box.style.setProperty("--lane", LANES[agent]);
  box.append(button);
  return box;
}

function contentOf(event) {
  const who = NAMES[event.agent] || event.agent;
  const target = event.args && event.args.name ? event.args.name : event.tool;
  const action = event.args && event.args.name ? "열람" : "도구";
  switch (event.kind) {
    case "send": return move("out", event.to, "협조전", firstLine(event.text), `팀장 → ${NAMES[event.to]} 협조전`, event.text);
    case "artifact": return move("back", event.agent, "결과물", event.agent === "reviewer" ? "검수 의견" : firstLine(event.text), `${who} → 팀장 결과물`, event.text);
    case "state": return make("span", `note ${STATES[event.state] === "중단" ? "stop" : "quiet"}`, `${STATES[event.state] || event.state} · 접수번호 ${(event.task || "").slice(0, 6)}`);
    case "think": return make("span", "note quiet", `생각${event.tokens ? ` · ${event.tokens.toLocaleString()} 토큰` : ""}`);
    case "tool": return pressable("note", `${action}: ${target}`, `${who} · ${action}: ${target}`, event.text);
    case "blocked": return pressable("note stop", `차단: ${target}`, "권한 차단", event.text);
    case "verdict": return pressable("note verdict", event.approved ? "승인" : "반려", event.approved ? "검수 승인" : "검수 반려 사유", event.issues.map((i) => `- ${i}`).join("\n") || "고칠 점이 없습니다.");
    case "submit": return make("span", "note", event.status);
    case "approve": return make("span", "note verdict", "사람이 결재함");
    default: return null;
  }
}

function drawEvents(status) {
  const list = $("events");
  const isNewJob = status.job !== drawn.job;
  if (isNewJob) list.replaceChildren();
  const from = isNewJob ? 0 : drawn.count;
  const follows = window.innerHeight + window.scrollY >= document.body.scrollHeight - 120;
  for (const event of status.events.slice(from)) {
    const content = contentOf(event);
    if (!content) continue;
    const row = make("li", isNewJob ? "row" : "row fresh");
    content.style.setProperty("--lane", content.style.getPropertyValue("--lane") || LANES[event.agent] || 1);
    content.title = event.time.slice(11, 19);
    row.append(content);
    list.append(row);
  }
  if (!isNewJob && follows && status.events.length > from) window.scrollTo({ top: document.body.scrollHeight });
  $("empty").hidden = status.events.length > 0;
}

function drawStamps(stamps) {
  $("stamps").replaceChildren(...stamps.map(({ name, mark }) => {
    const cell = make("li", "stamp");
    const box = make("div");
    const shape = RED.includes(mark) ? `red ${["반려", "중단"].includes(mark) ? "reject" : ""}` : "";
    if (mark) box.append(make("b", shape, mark));
    cell.append(make("span", "", name), box);
    return cell;
  }));
}

function guardRow(name, value, isOn) {
  const row = make("div");
  row.append(make("dt", "", name), make("dd", isOn ? "" : "off", value));
  return row;
}

function drawGuards({ harness, tokens, events }) {
  if (!harness) return;
  const blocked = events.filter((e) => e.kind === "blocked").length;
  const budget = guardRow("예산", harness.budget_on ? `${tokens.toLocaleString()} / ${harness.max_tokens.toLocaleString()} 토큰` : `꺼짐 (${tokens.toLocaleString()} 토큰 사용)`, harness.budget_on);
  if (harness.budget_on) {
    const meter = make("meter");
    Object.assign(meter, { min: 0, max: harness.max_tokens, high: harness.max_tokens * 0.8, value: tokens });
    meter.setAttribute("aria-label", "예산 사용량");
    budget.lastChild.append(meter);
  }
  $("guards").replaceChildren(
    guardRow("단계", `한 사람당 최대 ${harness.max_turns}번`, true),
    budget,
    guardRow("권한", harness.permission_on ? `켜짐 · 차단 ${blocked}건` : "꺼짐", harness.permission_on),
    guardRow("검수", `반려 시 최대 ${harness.max_revisions}번 수정`, true),
    guardRow("결재", harness.approval_on ? "사람이 승인해야 저장" : "꺼짐", harness.approval_on),
  );
}

function drawJobs({ jobs, job }) {
  const select = $("jobs");
  const options = jobs.map((name) => Object.assign(make("option", "", name), { value: name }));
  if (options.length !== select.length || select.options[0]?.value !== jobs[0]) select.replaceChildren(...options);
  if (job && select.value !== job) select.value = job;
}

function draw(status) {
  drawJobs(status);
  drawEvents(status);
  const stampKey = JSON.stringify(status.stamps) + status.job;
  if (stampKey !== drawn.stamps) drawStamps(status.stamps);
  drawGuards(status);
  const kinds = [...new Set(status.events.filter((e) => e.kind === "think").map((e) => SOURCES[e.source]))];
  $("source").textContent = kinds.join(", ");
  if (status.report && status.report !== drawn.report) openDetail("보고서", status.report);
  $("sign").hidden = !status.waiting;
  $("problem").hidden = !status.problem;
  $("problem").textContent = status.problem;
  drawn = { job: status.job, count: status.events.length, stamps: stampKey, report: status.report };
}

async function refresh() {
  try {
    const response = await fetch(`/api/status${wanted ? `?job=${encodeURIComponent(wanted)}` : ""}`);
    draw(await response.json());
  } catch (error) {
    $("problem").hidden = false;
    $("problem").textContent = "관제판 서버와 연결이 끊겼습니다. 'uv run lab up'을 실행한 창을 확인하세요.";
  }
  setTimeout(refresh, REFRESH);
}

$("jobs").addEventListener("change", (event) => { wanted = event.target.selectedIndex === 0 ? null : event.target.value; });
$("approve").addEventListener("click", async (event) => {
  event.target.disabled = true;
  try {
    const response = await fetch("/api/approve", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ job: drawn.job }) });
    const result = await response.json();
    $("notice").textContent = response.ok ? "결재했습니다. output/reports 폴더에 저장됐습니다." : result.error;
  } catch (error) {
    $("notice").textContent = "승인하지 못했습니다. 관제판 서버를 확인하세요.";
  }
  event.target.disabled = false;
});
refresh();
