/* Client logic for ApexForge Side-by-Side Comparison UI
   - Groups execution visually by LLM Turn (Turn 1..N)
   - Pairs every MCP Tool Call with its matching Result by call_id inside a single card
   - Displays plain-English Spanner PLAN efficiency explanations */

const state = {
  baseline: null,
  grounded: null,
  running: false,
  turns: { baseline: {}, grounded: {} },
  calls: { baseline: {}, grounded: {} },
};

function setStatus(agent, label, cls) {
  const el = document.getElementById(`status-${agent}`);
  el.textContent = label;
  el.className = `status-badge ${cls || ""}`.trim();
}

function updateMetrics(agent, data) {
  const strip = document.getElementById(`metrics-${agent}`);
  ["turns", "tool_calls", "retries", "total_tokens"].forEach((key) => {
    if (data[key] !== undefined) {
      const target = strip.querySelector(`[data-m="${key}"]`);
      if (target) target.textContent = Number(data[key]).toLocaleString();
    }
  });
  if (data.latency_ms !== undefined) {
    const target = strip.querySelector('[data-m="latency"]');
    if (target) target.textContent = `${(data.latency_ms / 1000).toFixed(1)}s`;
  }
  const turns = strip.querySelector('[data-m="turns"]').textContent;
  const calls = strip.querySelector('[data-m="tool_calls"]').textContent;
  document.getElementById(`timeline-summary-${agent}`).textContent =
    `${turns} Turns • ${calls} Tool Calls`;
}

function resetAgentPane(agent) {
  state[agent] = null;
  state.turns[agent] = {};
  state.calls[agent] = {};
  setStatus(agent, "Running…", "running");
  updateMetrics(agent, { turns: 0, tool_calls: 0, retries: 0, total_tokens: 0 });
  document.getElementById(`metrics-${agent}`).querySelector('[data-m="latency"]').textContent = "…";

  document.getElementById(`answer-${agent}`).textContent = "Executing agent…";
  document.getElementById(`trace-${agent}`).replaceChildren();
  document.getElementById(`plan-${agent}`).replaceChildren();

  const summaryEl = document.getElementById(`plan-summary-${agent}`);
  summaryEl.className = "plan-summary";
  summaryEl.textContent = "Waiting for Spanner query execution…";
  document.getElementById(`plan-ops-${agent}`).textContent = "Waiting for Spanner query…";
}

function ensureTurnGroup(agent, turnNum, meta = {}) {
  if (state.turns[agent][turnNum]) {
    const grp = state.turns[agent][turnNum];
    if (meta.turn_tokens) {
      grp.metaEl.textContent = formatTurnMeta(meta);
    }
    return grp;
  }

  const timeline = document.getElementById(`trace-${agent}`);
  const section = document.createElement("details");
  section.className = "turn-group";
  section.open = true;

  const header = document.createElement("summary");
  header.className = "turn-header";

  const titleWrap = document.createElement("span");
  titleWrap.className = "turn-title-wrap";
  const title = document.createElement("span");
  title.className = "turn-title";
  title.textContent =
    meta.turn_kind === "final_answer" ? `Turn ${turnNum} — Final Answer` : `Turn ${turnNum}`;
  titleWrap.appendChild(title);

  const metaEl = document.createElement("span");
  metaEl.className = "turn-meta";
  metaEl.textContent = formatTurnMeta(meta);

  header.append(titleWrap, metaEl);

  const body = document.createElement("div");
  body.className = "turn-body";

  if (meta.turn_explanation) {
    const expEl = document.createElement("div");
    expEl.className = "turn-explanation";
    expEl.textContent = meta.turn_explanation;
    body.appendChild(expEl);
  } else if (meta.turn_kind === "final_answer") {
    const note = document.createElement("div");
    note.className = "turn-final-note";
    note.textContent = "Synthesized final response from gathered tool results (0 tool calls in this turn).";
    body.appendChild(note);
  }

  section.append(header, body);
  timeline.appendChild(section);
  timeline.scrollTop = timeline.scrollHeight;

  const entry = { section, body, metaEl };
  state.turns[agent][turnNum] = entry;
  return entry;
}

function formatTurnMeta(meta) {
  const parts = [];
  if (meta.turn_tool_count > 0) {
    parts.push(`${meta.turn_tool_count} tool call${meta.turn_tool_count > 1 ? "s" : ""}`);
  } else if (meta.turn_kind === "final_answer") {
    parts.push("synthesis");
  }
  if (meta.turn_tokens) {
    parts.push(`${Number(meta.turn_tokens).toLocaleString()} tokens`);
  }
  return parts.join(" • ");
}

function addToolCallCard(agent, ev) {
  const turnNum = ev.turn || 1;
  const grp = ensureTurnGroup(agent, turnNum);
  const isKc = ev.service === "Knowledge Catalog" || (ev.tool || "").startsWith("kc_");

  const card = document.createElement("details");
  card.className = `call-card ${isKc ? "kc" : ""}`.trim();
  // Auto-open SQL/GQL or Knowledge Catalog context calls so users see queries immediately
  if (ev.sql || isKc) card.open = true;

  const summary = document.createElement("summary");

  const numSpan = document.createElement("span");
  numSpan.className = "call-num";
  numSpan.textContent = `#${ev.call_index || "?"}`;

  const svcPill = document.createElement("span");
  svcPill.className = `svc-pill ${isKc ? "kc" : ""}`.trim();
  svcPill.textContent = isKc ? "Knowledge Catalog" : "Spanner";

  const toolSpan = document.createElement("span");
  toolSpan.className = "trace-tool";
  toolSpan.textContent = ev.tool || "tool";

  const catSpan = document.createElement("span");
  catSpan.className = "cat-pill";
  catSpan.textContent = ev.category || (ev.sql ? "SQL Query" : "Tool");

  const stateSpan = document.createElement("span");
  stateSpan.className = "call-state";
  stateSpan.textContent = "Running…";

  summary.append(numSpan, svcPill, toolSpan, catSpan, stateSpan);

  const body = document.createElement("div");
  body.className = "call-body";

  if (ev.purpose) {
    const purposeEl = document.createElement("div");
    purposeEl.className = "call-purpose";
    purposeEl.textContent = `Purpose: ${ev.purpose}`;
    body.appendChild(purposeEl);
  }

  // Request block
  const reqWrap = document.createElement("div");
  const reqLabel = document.createElement("div");
  reqLabel.className = "io-label req";
  reqLabel.textContent = ev.sql
    ? `Sent to ${isKc ? "Knowledge Catalog" : "Spanner"} (SQL / GQL)`
    : `Sent to ${isKc ? "Knowledge Catalog" : "Spanner"}`;
  const reqPre = document.createElement("pre");
  reqPre.className = "code-block";
  reqPre.textContent = ev.sql ? ev.sql : JSON.stringify(ev.args || {}, null, 2);
  reqWrap.append(reqLabel, reqPre);

  // Response block (populated when matching tool_result arrives)
  const resWrap = document.createElement("div");
  const resLabel = document.createElement("div");
  resLabel.className = "io-label res";
  resLabel.textContent = "Returned Response";
  const resPre = document.createElement("pre");
  resPre.className = "code-block";
  resPre.textContent = "Waiting for response…";
  resWrap.append(resLabel, resPre);

  body.append(reqWrap, resWrap);
  card.append(summary, body);
  grp.body.appendChild(card);

  const timeline = document.getElementById(`trace-${agent}`);
  timeline.scrollTop = timeline.scrollHeight;

  state.calls[agent][ev.call_id] = { card, stateSpan, resLabel, resPre };
}

function attachToolResult(agent, ev) {
  const rec = state.calls[agent][ev.call_id];
  if (!rec) return;

  const dur = ev.duration_ms !== undefined ? ` · ${ev.duration_ms}ms` : "";
  if (ev.is_error) {
    rec.card.classList.add("err");
    rec.card.open = true;
    rec.stateSpan.className = "call-state err";
    rec.stateSpan.textContent = `Error${dur}`;
    rec.resLabel.className = "io-label err";
    rec.resLabel.textContent = "Returned Error";
  } else {
    rec.stateSpan.className = "call-state ok";
    rec.stateSpan.textContent = `OK${dur}`;
  }
  rec.resPre.textContent = ev.preview || "(empty response)";
}

function renderPlan(agent, plan) {
  const container = document.getElementById(`plan-${agent}`);
  container.replaceChildren();
  const badges = (plan && plan.badges) || [];
  badges.forEach((label) => {
    const span = document.createElement("span");
    let tone = "good";
    if (/WARN|TRAP|Error/i.test(label)) tone = "bad";
    else if (/TableScan/i.test(label)) tone = "warn";
    span.className = `badge ${tone}`;
    span.textContent = label;
    container.appendChild(span);
  });

  const summaryEl = document.getElementById(`plan-summary-${agent}`);
  const eff = (plan && plan.efficiency) || "";
  summaryEl.className = `plan-summary ${eff}`.trim();
  summaryEl.textContent =
    (plan && plan.layman_summary) || "No Spanner SQL/GQL query was captured for execution plan analysis.";

  const opsEl = document.getElementById(`plan-ops-${agent}`);
  if (plan && plan.operators && plan.operators.length > 0) {
    opsEl.textContent = plan.operators.join("\n  ↓ ");
  } else if (plan && plan.error) {
    opsEl.textContent = `PLAN error: ${plan.error}`;
  } else {
    opsEl.textContent = "No relational PLAN operators captured.";
  }
}

function applyRunModeLayout(mode) {
  const grid = document.querySelector(".comparison-grid");
  const baselineCard = document.getElementById("card-baseline");
  const groundedCard = document.getElementById("card-grounded");
  const deltaBar = document.getElementById("delta-bar");
  const runBtn = document.getElementById("run-btn");

  const showBaseline = mode === "both" || mode === "baseline";
  const showGrounded = mode === "both" || mode === "grounded";

  baselineCard.hidden = !showBaseline;
  groundedCard.hidden = !showGrounded;
  baselineCard.style.display = showBaseline ? "" : "none";
  groundedCard.style.display = showGrounded ? "" : "none";
  grid.classList.toggle("single-pane", mode !== "both");
  grid.style.gridTemplateColumns = mode === "both" ? "" : "1fr";

  if (mode !== "both") {
    deltaBar.hidden = true;
  } else {
    renderDeltaBar();
  }

  if (runBtn) {
    runBtn.textContent =
      mode === "baseline"
        ? "Run Baseline"
        : mode === "grounded"
        ? "Run Grounded"
        : "Run Comparison";
  }
}

function renderDeltaBar() {
  const bar = document.getElementById("delta-bar");
  const mode = document.querySelector('input[name="run-mode"]:checked')?.value || "both";
  if (mode !== "both" || !state.baseline || !state.grounded) {
    bar.hidden = true;
    return;
  }
  bar.hidden = false;
  const b = state.baseline;
  const g = state.grounded;
  document.getElementById("delta-turns").textContent = `${b.turns} → ${g.turns}`;
  document.getElementById("delta-retries").textContent = `${b.retries} → ${g.retries}`;
  document.getElementById("delta-tokens").textContent =
    `${b.total_tokens.toLocaleString()} → ${g.total_tokens.toLocaleString()}`;
  document.getElementById("delta-latency").textContent =
    `${(b.latency_ms / 1000).toFixed(1)}s → ${(g.latency_ms / 1000).toFixed(1)}s`;
}

function handleStreamEvent(payload) {
  const ag = payload.agent;
  if (payload.type === "turn_start") {
    ensureTurnGroup(ag, payload.turn, payload);
  } else if (payload.type === "tool_call") {
    addToolCallCard(ag, payload);
  } else if (payload.type === "tool_result") {
    attachToolResult(ag, payload);
  } else if (payload.type === "metrics_update") {
    updateMetrics(ag, payload);
  } else if (payload.type === "error") {
    setStatus(ag, "Error", "error");
    document.getElementById(`answer-${ag}`).textContent = `Error: ${payload.error}`;
  } else if (payload.type === "complete") {
    const m = payload.metrics;
    state[ag] = m;
    updateMetrics(ag, m);
    renderPlan(ag, m.spanner_plan);
    if (m.error) {
      setStatus(ag, "Error", "error");
      document.getElementById(`answer-${ag}`).textContent = `Error: ${m.error}`;
    } else {
      setStatus(ag, "Complete", "done");
      document.getElementById(`answer-${ag}`).textContent =
        m.final_answer || "(No text response returned)";
    }
    renderDeltaBar();
  }
}

async function runPrompt(promptText) {
  if (state.running || !promptText.trim()) return;
  const mode = document.querySelector('input[name="run-mode"]:checked').value;
  applyRunModeLayout(mode);
  state.running = true;
  document.getElementById("run-btn").disabled = true;
  document.getElementById("delta-bar").hidden = true;

  if (mode === "both" || mode === "baseline") resetAgentPane("baseline");
  if (mode === "both" || mode === "grounded") resetAgentPane("grounded");

  try {
    // 1. Start background job (fast <50ms POST — never blocked by 60s HTTP proxy timeouts)
    let startResp = null;
    let lastErr = null;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        startResp = await fetch("/api/runs", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt: promptText, mode }),
        });
        if (startResp.ok) break;
        lastErr = new Error(`HTTP ${startResp.status}`);
      } catch (e) {
        lastErr = e;
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
    if (!startResp || !startResp.ok) {
      throw lastErr || new Error("Failed to start agent run");
    }
    const { run_id: runId } = await startResp.json();

    // 2. Short-poll incremental telemetry every 1s with automatic transient-network retries
    let cursor = 0;
    let consecutiveErrors = 0;
    while (true) {
      try {
        const pollResp = await fetch(`/api/runs/${encodeURIComponent(runId)}?after=${cursor}`, {
          cache: "no-store",
        });
        if (!pollResp.ok) {
          throw new Error(`HTTP ${pollResp.status}`);
        }
        const batch = await pollResp.json();
        consecutiveErrors = 0;

        for (const ev of batch.events || []) {
          handleStreamEvent(ev);
        }
        cursor = batch.next_index ?? cursor;

        const sec = Math.floor((batch.elapsed_ms || 0) / 1000);
        if ((mode === "both" || mode === "baseline") && !state.baseline) {
          setStatus("baseline", `Running… ${sec}s`, "running");
        }
        if ((mode === "both" || mode === "grounded") && !state.grounded) {
          setStatus("grounded", `Running… ${sec}s`, "running");
        }

        if (batch.done) break;
      } catch (pollErr) {
        consecutiveErrors += 1;
        if (consecutiveErrors >= 8) {
          throw pollErr;
        }
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
  } catch (err) {
    if (mode !== "grounded" && !state.baseline) setStatus("baseline", `Failed: ${err.message}`, "error");
    if (mode !== "baseline" && !state.grounded) setStatus("grounded", `Failed: ${err.message}`, "error");
  } finally {
    state.running = false;
    document.getElementById("run-btn").disabled = false;
  }
}

async function init() {
  document.querySelectorAll('input[name="run-mode"]').forEach((radio) => {
    radio.addEventListener("change", () => applyRunModeLayout(radio.value));
  });
  const initialMode = document.querySelector('input[name="run-mode"]:checked')?.value || "both";
  applyRunModeLayout(initialMode);

  const res = await fetch("/api/questions");
  const data = await res.json();
  const cfg = data.config || {};
  document.getElementById("env-subtitle").textContent =
    `Project: ${cfg.project} • Spanner: ${cfg.spanner_instance}/${cfg.spanner_database} (${cfg.kc_location}) • Model: ${cfg.agent_model} (global)`;

  const pills = document.getElementById("question-pills");
  (data.questions || []).forEach((q) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "q-pill";

    const idSpan = document.createElement("span");
    idSpan.className = "q-id";
    idSpan.textContent = q.id;
    const titleSpan = document.createElement("span");
    titleSpan.textContent = q.title;
    const modSpan = document.createElement("span");
    modSpan.className = "q-mod";
    modSpan.textContent = q.modality;

    btn.append(idSpan, titleSpan, modSpan);
    btn.addEventListener("click", () => {
      pills.querySelectorAll(".q-pill.selected").forEach((el) => el.classList.remove("selected"));
      btn.classList.add("selected");
      const input = document.getElementById("prompt-input");
      input.value = q.prompt;
      input.focus();
    });
    pills.appendChild(btn);
  });

  document.getElementById("prompt-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runPrompt(document.getElementById("prompt-input").value);
  });
}

init().catch((err) => {
  document.getElementById("env-subtitle").textContent = `Failed to initialize UI: ${err.message}`;
});
