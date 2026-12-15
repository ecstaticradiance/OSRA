/* Advisor OSRA — Frontend Logic (Chat-first) */

const state = {
    graph: { nodes: [], edges: [] },
};

/* ===== API helpers ===== */

// Превращает любую ошибку/объект в читаемую строку (не "[object Object]")
function errText(e) {
    if (e == null) return "Неизвестная ошибка";
    if (typeof e === "string") return e;
    if (e instanceof Error) return e.message || String(e);
    if (typeof e === "object") {
        try { return JSON.stringify(e); } catch (_) { return String(e); }
    }
    return String(e);
}

function normalizeDetail(detail) {
    if (detail == null) return "";
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
        return detail.map(d => {
            if (typeof d === "string") return d;
            if (d && d.msg) return d.msg;
            try { return JSON.stringify(d); } catch (_) { return String(d); }
        }).join("; ");
    }
    try { return JSON.stringify(detail); } catch (_) { return String(detail); }
}

async function apiGet(path, timeout = 15000) {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), timeout);
    try {
        const res = await fetch(path, { signal: ctrl.signal });
        if (!res.ok) {
            let detail = "";
            try { detail = normalizeDetail((await res.json()).detail); } catch (e) {}
            throw new Error(detail || `GET ${path} -> ${res.status}`);
        }
        return await res.json();
    } finally {
        clearTimeout(t);
    }
}

async function apiPost(path, body, timeout = 120000) {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), timeout);
    try {
        const res = await fetch(path, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
            signal: ctrl.signal,
        });
        if (!res.ok) {
            let detail = "";
            try { detail = normalizeDetail((await res.json()).detail); } catch (e) {}
            throw new Error(detail || `POST ${path} -> ${res.status}`);
        }
        return await res.json();
    } finally {
        clearTimeout(t);
    }
}

/* ===== Markdown-подобный рендер ===== */
function renderMarkdown(text) {
    let html = escapeHtml(text);
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    html = html.replace(/^### (.*)$/gm, "<h3>$1</h3>");
    html = html.replace(/^## (.*)$/gm, "<h2>$1</h2>");
    html = html.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    html = html.replace(/\*(.+?)\*/g, "<i>$1</i>");
    html = html.replace(/^- (.*)$/gm, "<li>$1</li>");
    html = html.replace(/(<li>.*<\/li>\n?)+/g, m => "<ul>" + m + "</ul>");
    html = html.replace(/\n/g, "<br>");
    return html;
}

function escapeHtml(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

/* ===== Chat ===== */
const messagesEl = document.getElementById("chat-messages");
const inputEl = document.getElementById("chat-input");
const sendBtn = document.getElementById("btn-send");

function addMessage(role, textHtml, opts = {}) {
    const wrapper = document.createElement("div");
    wrapper.className = `message ${role}`;
    const body = document.createElement("div");
    body.className = "message-body";

    const name = document.createElement("div");
    name.className = "message-name";
    name.textContent = role === "user" ? "Вы" : "🛡️ Advisor";
    body.appendChild(name);

    const text = document.createElement("div");
    text.className = "message-text";
    text.innerHTML = textHtml;
    body.appendChild(text);

    if (opts.steps) {
        const traceBtn = document.createElement("button");
        traceBtn.className = "trace-toggle";
        traceBtn.textContent = "📋 Как это решалось (шаги агента)";
        const stepsDiv = document.createElement("div");
        stepsDiv.className = "trace-steps";
        stepsDiv.style.display = "none";
        stepsDiv.innerHTML = opts.steps.map(s => {
            let detail = "";
            if (s.detail && typeof s.detail === "object") detail = escapeHtml(JSON.stringify(s.detail)).slice(0, 300);
            else if (s.detail) detail = escapeHtml(String(s.detail)).slice(0, 300);
            else if (s.source) detail = `${escapeHtml(s.source)} → ${escapeHtml(s.destination)}`;
            else if (s.verdict) detail = `verdict: ${escapeHtml(s.verdict)}`;
            if (s.resonance !== undefined && s.resonance !== null) {
                detail += `<br><span style="color:var(--accent)">R (S0/Kuramoto) = ${s.resonance}</span>`;
            }
            return `<div class="trace-step"><b>${escapeHtml(s.step)}</b><br>${detail}</div>`;
        }).join("");
        traceBtn.addEventListener("click", () => {
            stepsDiv.style.display = stepsDiv.style.display === "none" ? "block" : "none";
        });
        body.appendChild(traceBtn);
        body.appendChild(stepsDiv);
    }

    if (opts.ledger) {
        const lg = document.createElement("div");
        lg.className = "hash-box";
        lg.style.marginTop = "8px";
        lg.style.fontSize = "12px";
        lg.innerHTML = `🔏 Запись журнала #${opts.ledger.index}: <code>${opts.ledger.hash.slice(0, 24)}...</code>`;
        body.appendChild(lg);
    }

    if (opts.scenario) {
        const sc = document.createElement("div");
        sc.className = "badge badge-ok";
        sc.style.marginTop = "8px";
        sc.style.display = "inline-block";
        sc.textContent = `🧩 Сценарий: ${opts.scenario}`;
        body.appendChild(sc);
    }

    wrapper.appendChild(body);
    messagesEl.appendChild(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return wrapper;
}

function addTyping() {
    const wrapper = document.createElement("div");
    wrapper.className = "message agent typing";
    wrapper.innerHTML = `<div class="message-body"><div class="dot"></div><div class="dot"></div><div class="dot"></div></div>`;
    messagesEl.appendChild(wrapper);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return wrapper;
}

async function sendMessage(text) {
    let q = text.trim();
    if (!q) return;
    let forceScenario = null;
    const scMatch = q.match(/^\/scenario\s+(\w+)\s*$/i);
    if (scMatch) {
        forceScenario = scMatch[1].toLowerCase();
        q = q.replace(/^\/scenario\s+\w+\s*/i, "").trim();
        if (!q) {
            addMessage("agent", "Сценарий принудительно задан. Напишите вопрос.");
            return;
        }
    }
    inputEl.value = "";
    addMessage("user", escapeHtml(text.trim()));
    const typing = addTyping();

    try {
        const chatBody = { message: q };
        if (forceScenario) chatBody.force_scenario = forceScenario;
        const data = await apiPost("/api/chat", chatBody);

        const steps = (data.steps || []).map(s => ({
            step: s.step,
            detail: s.detail || s.note || s.source || s.queries || null,
            source: s.source,
            destination: s.destination,
            verdict: s.verdict,
            resonance: s.kuramoto_resonance,
        }));
        const scenarioStep = (data.steps || []).find(s => s.step === "scenario");
        addMessage("agent", renderMarkdown(data.answer), {
            steps,
            ledger: data.ledger_entry,
            scenario: scenarioStep && scenarioStep.detail ? scenarioStep.detail.scenario : null,
        });

        if (data.graph) {
            state.graph.nodes = data.graph.nodes;
            state.graph.edges = data.graph.edges;
            state.graph.offshore = data.graph.offshore_entities || [];
            updateStatCards();
            populateSelectors();
            renderEdgesTable();
            renderGraph();
        }
        // активное окно S0 для подсветки
        const aw = data.provenance_package && data.provenance_package.symbolic_proof
            ? data.provenance_package.symbolic_proof.active_window : null;
        state.activeWindow = aw ? new Set(aw) : new Set();
        if (graphView.highlight === "active") drawGraph();
    } catch (e) {
        addMessage("agent", `<span style="color:var(--danger)">⚠️ Ошибка: ${escapeHtml(errText(e))}</span>`);
    } finally {
        typing.remove();
    }
}

sendBtn.addEventListener("click", () => sendMessage(inputEl.value));
inputEl.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage(inputEl.value);
    }
});

document.querySelectorAll(".chip").forEach(chip => {
    chip.addEventListener("click", () => sendMessage(chip.dataset.q));
});

/* ===== Uploads (A1/A2) ===== */
const fileInput = document.getElementById("chat-file");
const urlToggleBtn = document.getElementById("btn-url-toggle");
const urlRow = document.getElementById("url-row");

urlToggleBtn.addEventListener("click", () => {
    urlRow.style.display = urlRow.style.display === "none" ? "flex" : "none";
});

fileInput.addEventListener("change", async () => {
    const file = fileInput.files[0];
    if (!file) return;
    addMessage("user", `📎 Загрузка файла: <b>${escapeHtml(file.name)}</b>`);
    const typing = addTyping();
    try {
        const fd = new FormData();
        fd.append("file", file);
        const res = await fetch("/api/upload", { method: "POST", body: fd });
        if (!res.ok) {
            let detail = "";
            try { detail = normalizeDetail((await res.json()).detail); } catch (e) {}
            throw new Error(detail || `HTTP ${res.status}`);
        }
        const data = await res.json();
        await pollIngestTask(data.task_id, typing, `Файл «${file.name}»`);
    } catch (e) {
        typing.remove();
        addMessage("agent", `<span style="color:var(--danger)">⚠️ Ошибка загрузки: ${escapeHtml(errText(e))}</span>`);
    } finally {
        fileInput.value = "";
    }
});

document.getElementById("btn-url-import").addEventListener("click", async () => {
    const url = document.getElementById("chat-url").value.trim();
    if (!url) return;
    addMessage("user", `🔗 Импорт по URL: <b>${escapeHtml(url)}</b>`);
    const typing = addTyping();
    try {
        const data = await apiPost("/api/upload_url", { url }, 20000);
        await pollIngestTask(data.task_id, typing, `URL: ${url}`);
    } catch (e) {
        typing.remove();
        addMessage("agent", `<span style="color:var(--danger)">⚠️ Ошибка импорта: ${escapeHtml(errText(e))}</span>`);
    } finally {
        document.getElementById("chat-url").value = "";
        urlRow.style.display = "none";
    }
});

async function pollIngestTask(taskId, typingEl, label) {
    if (typingEl) typingEl.remove();
    addMessage("agent", `<i>⏳ Обработка ${escapeHtml(label)} (LLM извлекает триплеты)...</i>`);
    let done = false;
    const statusMsg = document.createElement("div");
    statusMsg.className = "message agent";
    statusMsg.innerHTML = `<div class="message-body"><div class="message-text"><i>⏳ Опрос статуса...</i></div></div>`;
    messagesEl.appendChild(statusMsg);
    try {
        for (let i = 0; i < 60; i++) {
            await new Promise(r => setTimeout(r, 2500));
            const st = await apiGet(`/api/ingest_status/${taskId}`, 10000);
            if (st.status === "done") {
                const n = st.triplets_added.length;
                let html = `✅ Обработка завершена: добавлено <b>${n}</b> триплетов (всего рёбер: ${st.total_edges}).`;
                if (n > 0) {
                    html += "<br><small>" + st.triplets_added.slice(0, 5).map(t =>
                        `• ${escapeHtml(t.subject)} --${escapeHtml(t.predicate)}--> ${escapeHtml(t.object)}`
                    ).join("<br>") + "</small>";
                }
                statusMsg.querySelector(".message-text").innerHTML = html;
                await loadGraphState();
                done = true;
                break;
            } else if (st.status === "error") {
                statusMsg.querySelector(".message-text").innerHTML = `❌ Ошибка: ${escapeHtml(st.detail || "неизвестно")}`;
                done = true;
                break;
            }
        }
        if (!done) statusMsg.querySelector(".message-text").innerHTML = "⏱️ Превышено время ожидания. Проверьте /api/ingest_status.";
    } catch (e) {
        statusMsg.querySelector(".message-text").innerHTML = `⚠️ ${escapeHtml(e.message)}`;
    }
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

/* ===== Navigation ===== */
document.querySelectorAll(".nav-item").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const view = btn.dataset.view;
        document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
        const el = document.getElementById(view);
        el.classList.add("active");
        if (view === "graph") renderGraph();
    });
});

/* ===== Graph state ===== */
async function loadGraphState() {
    try {
        const data = await apiGet("/api/state");
        state.graph.nodes = data.nodes;
        state.graph.edges = data.edges;
        state.graph.offshore = data.offshore_entities || [];
        state.graphVersion = data.graph_version;
        updateStatCards();
        populateSelectors();
        renderEdgesTable();
        renderGraph();
        setApiStatus(true);
    } catch (e) {
        setApiStatus(false, e.message);
    }
}

function updateStatCards() {
    const el = document.getElementById("graph-summary");
    if (el) {
        el.innerHTML = `Граф: <b>${state.graph.nodes.length}</b> узлов, <b>${state.graph.edges.length}</b> рёбер<br>версия: ${state.graphVersion ?? "?"}`;
    }
}

function populateSelectors() {
    const nodes = state.graph.nodes;
    ["audit-source", "audit-destination"].forEach(id => {
        const sel = document.getElementById(id);
        if (!sel) return;
        sel.innerHTML = "";
        nodes.forEach(n => {
            const opt = document.createElement("option");
            opt.value = n;
            opt.textContent = n;
            sel.appendChild(opt);
        });
    });
    const as = document.getElementById("audit-source");
    const ad = document.getElementById("audit-destination");
    if (as && nodes.includes("A")) as.value = "A";
    if (ad && nodes.includes("Ya")) ad.value = "Ya";
}

// Приводит ребро к объекту {subject, object, weight, predicate, source}
function normalizeEdge(e) {
    if (Array.isArray(e)) {
        return {
            subject: String(e[0] ?? ""),
            object: String(e[1] ?? ""),
            weight: Number(e[2] ?? 0),
            predicate: String(e[3] ?? ""),
            source: e[4] || "база",
        };
    }
    return {
        subject: String(e.subject ?? ""),
        object: String(e.object ?? ""),
        weight: Number(e.weight ?? 0),
        predicate: String(e.predicate ?? ""),
        source: e.source || "база",
    };
}

function renderEdgesTable() {
    const tbody = document.querySelector("#edges-table tbody");
    if (!tbody) return;
    tbody.innerHTML = "";
    (state.graph.edges || []).slice(0, 500).forEach(raw => {
        const e = normalizeEdge(raw);
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${escapeHtml(e.subject)}</td>
            <td>${escapeHtml(e.predicate)}</td>
            <td>${escapeHtml(e.object)}</td>
            <td>${e.weight.toFixed(2)}</td>
            <td>${escapeHtml(e.source)}</td>`;
        tbody.appendChild(tr);
    });
}

/* Canvas graph renderer */
// ---------- force-directed layout (без внешних библиотек) ----------
const GRAPH_MAX_NODES = 48;

function selectGraphSubset() {
    const edges = (state.graph.edges || []).map(normalizeEdge);
    const degree = {};
    edges.forEach(e => {
        degree[e.subject] = (degree[e.subject] || 0) + 1;
        degree[e.object] = (degree[e.object] || 0) + 1;
    });
    const ranked = Object.keys(degree).sort((a, b) => (degree[b] || 0) - (degree[a] || 0));
    const selected = new Set(ranked.slice(0, 25));
    edges.forEach(e => {
        if (selected.has(e.subject) && !selected.has(e.object) && selected.size < GRAPH_MAX_NODES) selected.add(e.object);
        if (selected.has(e.object) && !selected.has(e.subject) && selected.size < GRAPH_MAX_NODES) selected.add(e.subject);
    });
    const selEdges = edges.filter(e => selected.has(e.subject) && selected.has(e.object));
    return { nodes: [...selected], edges: selEdges };
}

function connectedComponents(nodes, edges) {
    const adj = {};
    nodes.forEach(n => { adj[n] = []; });
    edges.forEach(e => { adj[e.subject].push(e.object); adj[e.object].push(e.subject); });
    const seen = new Set();
    const comps = [];
    nodes.forEach(n => {
        if (seen.has(n)) return;
        const comp = [];
        const stack = [n];
        seen.add(n);
        while (stack.length) {
            const cur = stack.pop();
            comp.push(cur);
            (adj[cur] || []).forEach(nb => {
                if (!seen.has(nb)) { seen.add(nb); stack.push(nb); }
            });
        }
        comps.push(comp);
    });
    return comps;
}

function forceLayout(nodes, edges, W, H) {
    const pos = {};
    const n = nodes.length;
    const cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - 80;
    nodes.forEach((node, i) => {
        const angle = (2 * Math.PI * i) / Math.max(1, n) - Math.PI / 2;
        pos[node] = { x: cx + R * Math.cos(angle), y: cy + R * Math.sin(angle) };
    });

    const area = (W * H) / Math.max(1, n);
    const k = Math.sqrt(area) * 1.1;
    const iterations = 220;
    const dt = 0.04;

    for (let iter = 0; iter < iterations; iter++) {
        const disp = {};
        nodes.forEach(node => { disp[node] = { x: 0, y: 0 }; });
        for (let i = 0; i < n; i++) {
            for (let j = i + 1; j < n; j++) {
                const a = nodes[i], b = nodes[j];
                let dx = pos[a].x - pos[b].x;
                let dy = pos[a].y - pos[b].y;
                let dist = Math.sqrt(dx * dx + dy * dy) || 1e-6;
                const force = (k * k) / dist;
                dx /= dist; dy /= dist;
                disp[a].x += dx * force; disp[a].y += dy * force;
                disp[b].x -= dx * force; disp[b].y -= dy * force;
            }
        }
        edges.forEach(e => {
            const a = pos[e.subject], b = pos[e.object];
            if (!a || !b) return;
            let dx = b.x - a.x, dy = b.y - a.y;
            let dist = Math.sqrt(dx * dx + dy * dy) || 1e-6;
            const want = 95;
            const force = (dist - want) * 0.02;
            dx /= dist; dy /= dist;
            disp[e.subject].x += dx * force; disp[e.subject].y += dy * force;
            disp[e.object].x -= dx * force; disp[e.object].y -= dy * force;
        });
        nodes.forEach(node => {
            let dx = disp[node].x, dy = disp[node].y;
            const len = Math.sqrt(dx * dx + dy * dy) || 1e-6;
            dx = dx / len * Math.min(len, 40);
            dy = dy / len * Math.min(len, 40);
            pos[node].x += dx * dt;
            pos[node].y += dy * dt;
            pos[node].x = Math.max(60, Math.min(W - 60, pos[node].x));
            pos[node].y = Math.max(60, Math.min(H - 60, pos[node].y));
        });
    }
    return pos;
}

// Примитив «круг» для full-режима
function circularPositions(nodes, W, H) {
    const pos = {};
    const n = nodes.length;
    const cx = W / 2, cy = H / 2, R = Math.min(W, H) / 2 - 60;
    nodes.forEach((node, i) => {
        const angle = (2 * Math.PI * i) / Math.max(1, n) - Math.PI / 2;
        pos[node] = { x: cx + R * Math.cos(angle), y: cy + R * Math.sin(angle) };
    });
    return pos;
}

const graphView = { scale: 1, tx: 0, ty: 0, mode: "subset", highlight: "active", dirty: true };

function drawGraph() {
    const canvas = document.getElementById("graph-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const W = canvas.width, H = canvas.height;

    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(0, 0, W, H);
    ctx.restore();

    ctx.save();
    ctx.translate(graphView.tx, graphView.ty);
    ctx.scale(graphView.scale, graphView.scale);

    const full = graphView.mode === "full";
    const { nodes, edges } = full
        ? { nodes: state.graph.nodes.slice(), edges: (state.graph.edges || []).map(normalizeEdge) }
        : selectGraphSubset();
    if (!nodes.length) { ctx.restore(); return; }

    const activeSet = (state.activeWindow || new Set());

    let pos;
    if (!full) {
        const comps = connectedComponents(nodes, edges);
        const cols = Math.ceil(Math.sqrt(comps.length));
        const cellW = W / Math.max(1, cols);
        const cellH = H / Math.max(1, Math.ceil(comps.length / cols));
        pos = {};
        comps.forEach((comp, ci) => {
            const ox = (ci % cols) * cellW + cellW / 2;
            const oy = Math.floor(ci / cols) * cellH + cellH / 2;
            const localEdges = edges.filter(e => comp.includes(e.subject) && comp.includes(e.object));
            const localPos = forceLayout(comp, localEdges, cellW * 0.9, cellH * 0.9);
            comp.forEach(node => {
                pos[node] = {
                    x: ox + (localPos[node].x - cellW * 0.45),
                    y: oy + (localPos[node].y - cellH * 0.45),
                };
            });
        });
    } else {
        pos = circularPositions(nodes, W, H);
    }

    edges.forEach(e => {
        const a = pos[e.subject], b = pos[e.object];
        if (!a || !b) return;
        const offshore = state.graph.offshore.includes(e.subject) || state.graph.offshore.includes(e.object);
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.strokeStyle = offshore ? "rgba(239,68,68,0.45)" : "rgba(59,130,246,0.4)";
        ctx.lineWidth = full ? 0.6 : 1 + Math.min(2.5, e.weight * 2);
        ctx.stroke();
    });

    const placed = [];
    nodes.forEach(node => {
        const p = pos[node];
        if (!p) return;
        const isOffshore = state.graph.offshore.includes(node);
        const isActive = graphView.highlight === "active" && activeSet.has(node);

        // ореол активного окна
        if (isActive) {
            ctx.beginPath();
            ctx.arc(p.x, p.y, 24, 0, 2 * Math.PI);
            ctx.strokeStyle = "#f59e0b";
            ctx.lineWidth = 3;
            ctx.stroke();
        }

        ctx.beginPath();
        ctx.arc(p.x, p.y, full ? 6 : 16, 0, 2 * Math.PI);
        ctx.fillStyle = isOffshore ? "#ef4444" : (isActive ? "#f59e0b" : "#3b82f6");
        ctx.fill();
        ctx.strokeStyle = "#e2e8f0";
        ctx.lineWidth = 1.5;
        ctx.stroke();

        if (full) return;

        const label = String(node);
        const lw = ctx.measureText ? Math.min(180, ctx.measureText(label).width) : 60;
        let collide = placed.some(o =>
            Math.abs(o.x - p.x) < (lw + 10) / 2 + (o.w + 10) / 2 &&
            Math.abs(o.y - (p.y - 28)) < 14
        );
        if (!collide) {
            ctx.font = "10px Segoe UI";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillStyle = "rgba(15,23,42,0.65)";
            ctx.fillRect(p.x - lw / 2 - 4, p.y - 36, lw + 8, 16);
            ctx.fillStyle = "#e2e8f0";
            ctx.fillText(label, p.x, p.y - 28);
            placed.push({ x: p.x, y: p.y - 28, w: lw });
        }
    });

    ctx.restore();
}

function setupGraphInteractions() {
    const canvas = document.getElementById("graph-canvas");
    if (!canvas) return;

    canvas.addEventListener("wheel", e => {
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.12 : 0.89;
        graphView.scale = Math.max(0.25, Math.min(4, graphView.scale * factor));
        drawGraph();
    }, { passive: false });

    let dragging = false, lastX = 0, lastY = 0;
    canvas.addEventListener("mousedown", e => {
        dragging = true;
        lastX = e.clientX; lastY = e.clientY;
        canvas.style.cursor = "grabbing";
    });
    window.addEventListener("mousemove", e => {
        if (!dragging) return;
        graphView.tx += e.clientX - lastX;
        graphView.ty += e.clientY - lastY;
        lastX = e.clientX; lastY = e.clientY;
        drawGraph();
    });
    window.addEventListener("mouseup", () => {
        dragging = false;
        canvas.style.cursor = "grab";
    });

    const modeSel = document.getElementById("graph-mode");
    const hlSel = document.getElementById("graph-highlight");
    const refreshBtn = document.getElementById("btn-graph-refresh");
    if (modeSel) modeSel.addEventListener("change", () => {
        graphView.mode = modeSel.value;
        graphView.scale = 1; graphView.tx = 0; graphView.ty = 0;
        drawGraph();
    });
    if (hlSel) hlSel.addEventListener("change", () => {
        graphView.highlight = hlSel.value;
        drawGraph();
    });
    if (refreshBtn) refreshBtn.addEventListener("click", () => drawGraph());
}

function renderGraph() {
    setupGraphInteractions();
    drawGraph();
}

/* ===== Ingest (вкладка) ===== */
document.getElementById("btn-ingest").addEventListener("click", async () => {
    const docText = document.getElementById("doc-text").value.trim();
    const statusEl = document.getElementById("ingest-result");
    if (!docText) { statusEl.className = "inline-status err"; statusEl.textContent = "Введите текст документа"; return; }
    statusEl.className = "inline-status";
    statusEl.textContent = "Парсинг через Mercury...";
    try {
        const r = await apiPost("/api/ingest", { document_text: docText });
        statusEl.className = "inline-status ok";
        statusEl.textContent = `Добавлено триплетов: ${r.triplets_added.length} (всего рёбер: ${r.total_edges})`;
        await loadGraphState();
    } catch (e) {
        statusEl.className = "inline-status err";
        statusEl.textContent = `Ошибка: ${errText(e)}`;
    }
});

/* ===== Audit / Ledger ===== */
document.getElementById("btn-ledger").addEventListener("click", async () => {
    const statusEl = document.getElementById("ledger-status");
    const container = document.getElementById("ledger-results");
    statusEl.className = "inline-status";
    statusEl.textContent = "Проверка...";
    try {
        const verify = await apiGet("/api/ledger/verify", 20000);
        const ledger = await apiGet("/api/ledger", 20000);

        statusEl.className = "inline-status " + (verify.valid ? "ok" : "err");
        statusEl.textContent = verify.valid
            ? `✅ Журнал целостен (${verify.entries} записей)`
            : `❌ Найдено нарушений: ${verify.errors.length}`;

        let html = `
            <div class="panel" style="margin-bottom:10px">
                <h2>Что это такое?</h2>
                <div class="message-text" style="font-size:13px;color:var(--text-dim)">
                    Каждый ответ агента записывается в <b>неизменяемый журнал</b>:
                    <ul>
                        <li><b>Хэш (SHA-256)</b> — отпечаток содержимого записи. Любое изменение ломает хэш.</li>
                        <li><b>Цепочка</b> — каждая запись ссылается на хэш предыдущей (ретроактивно скрепляет весь журнал).</li>
                        <li><b>Подпись Ed25519</b> — криптографическая подпись сервера, гарантирующая авторство.</li>
                    </ul>
                    Проверить вручную: <code>python verify_ledger.py</code>
                </div>
            </div>`;

        html += `<h2>Записи журнала (${ledger.entries.length})</h2>`;

        if (ledger.entries.length === 0) {
            html += `<div class="panel">Журнал пуст. Задайте вопрос в чате — решение будет подписано.</div>`;
        } else {
            html += ledger.entries.slice().reverse().map(e => {
                const p = e.payload || {};
                const msg = p.message || "";
                const pkg = p.provenance_package || {};
                const tree = pkg.symbolic_proof || {};
                const verdict = tree.final_verdict || "—";
                const vCls = verdict === "VIOLATION" ? "badge-violation" : "badge-ok";
                const steps = (p.steps || []).map(s => s.step).join(", ") || "—";
                const tools = (p.steps || []).filter(s => s.calls).flatMap(s => s.calls || []).map(c => c.tool).join(", ");
                const time = new Date(e.timestamp).toLocaleString();

                return `
                <div class="tree-step ${verdict === "VIOLATION" ? "violation" : "ok"}">
                    <div class="tree-path">#${e.index} · ${time}</div>
                    <div class="tree-meta">
                        <span>Вопрос: <b>${escapeHtml(msg.slice(0, 120))}</b></span>
                        <span>Вердикт: <span class="badge ${vCls}">${verdict}</span></span>
                        ${tree.kuramoto_resonance !== undefined && tree.kuramoto_resonance !== null
                            ? `<span>R/S0: <b>${tree.kuramoto_resonance}</b></span>` : ""}
                    </div>
                    <div class="tree-meta">
                        <span>Шаги: <b>${escapeHtml(steps)}</b></span>
                        ${tools ? `<span>Инструменты: <b>${escapeHtml(tools)}</b></span>` : ""}
                    </div>
                    <div class="tree-meta">
                        <span>Хэш: <code style="font-size:11px">${e.hash.slice(0, 32)}...</code></span>
                    </div>
                    <div class="tree-meta">
                        <span>Подпись: <code style="font-size:11px">${e.signature.slice(0, 24)}...</code></span>
                    </div>
                    <div class="tree-meta" style="margin-top:8px">
                        <button class="btn-small verify-btn" data-idx="${e.index}">🔁 Пересчитать и сравнить</button>
                        <a class="btn-small" style="text-decoration:none" href="/api/ledger/${e.index}/package" download="package_${e.index}.json">⬇️ Пакет верификации</a>
                        <span class="verify-result" id="verify-result-${e.index}"></span>
                    </div>
                </div>`;
            }).join("");
        }

        html += `
            <div class="panel" style="margin-top:12px">
                <h2>Публичный ключ верификации</h2>
                <pre style="background:var(--bg);border-radius:8px;padding:10px;font-size:11px;overflow-x:auto">${escapeHtml(ledger.public_key_pem)}</pre>
            </div>`;

        container.innerHTML = html;

        document.querySelectorAll(".verify-btn").forEach(btn => {
            btn.addEventListener("click", async () => {
                const idx = btn.dataset.idx;
                const resultEl = document.getElementById(`verify-result-${idx}`);
                resultEl.textContent = "Проверка...";
                resultEl.style.color = "var(--text-dim)";
                try {
                    const v = await apiPost("/api/verify_solution", { ledger_index: Number(idx) }, 60000);
                    if (v.match) {
                        resultEl.textContent = `✅ совпадает (${v.recomputed.verdict}, R=${v.recomputed.R})`;
                        resultEl.style.color = "var(--success)";
                    } else {
                        resultEl.textContent = `❌ НЕ совпадает: записано ${v.recorded.verdict}, пересчитано ${v.recomputed.verdict}`;
                        resultEl.style.color = "var(--danger)";
                    }
                } catch (e) {
                    resultEl.textContent = `⚠️ ${escapeHtml(e.message)}`;
                    resultEl.style.color = "var(--danger)";
                }
            });
        });
    } catch (e) {
        statusEl.className = "inline-status err";
        statusEl.textContent = `Ошибка: ${errText(e)}`;
    }
});

document.getElementById("btn-audit").addEventListener("click", async () => {
    const src = document.getElementById("audit-source").value;
    const dst = document.getElementById("audit-destination").value;
    const container = document.getElementById("audit-results");
    container.innerHTML = `<div class="loader"><div class="spinner"></div>Формирование Decision-Grade пакета...</div>`;
    try {
        const data = await apiPost("/api/investigate", { source: src, destination: dst });
        container.innerHTML = renderAuditPackage(data.provenance_package);
    } catch (e) {
        container.innerHTML = `<div class="panel"><span class="badge badge-violation">Ошибка</span> ${escapeHtml(errText(e))}</div>`;
    }
});

function renderAuditPackage(pkg) {
    const tree = pkg.symbolic_proof;
    const verdict = tree.final_verdict;
    const cls = verdict === "VIOLATION" ? "badge-violation" : verdict === "INSUFFICIENT_DATA" ? "badge-warning" : "badge-ok";
    const resonance = tree.kuramoto_resonance;
    const windowSize = tree.oscilatory_active_window_size;
    const phys = pkg.physical_proof || {};
    const causal = phys.causal_trace || {};
    const pert = causal.perturbation || {};
    const noise = causal.noise_probe || {};
    const twoLevel = tree.two_level_audit || {};

    const causalHtml = pert.top_causal_nodes && pert.top_causal_nodes.length ? `
        <div class="panel" style="margin-top:10px">
            <h2>Каузальный след (L1)</h2>
            <div class="tree-meta">R0 (базовый резонанс): <b>${pert.R0}</b></div>
            <div class="tree-meta">Вклад узлов (φ): <b>${pert.top_causal_nodes.slice(0, 5).map(x => `${escapeHtml(x.node)} (${x.phi})`).join(", ")}</b></div>
            <div class="tree-meta">Устойчивость (noise-probe): <b>${noise.is_robust ? "✅ устойчив" : "⚠️ хрупкий"}</b> (S=${noise.stability_S})</div>
        </div>` : "";

    const twoLevelHtml = twoLevel.status === "ok" ? `
        <div class="panel" style="margin-top:10px">
            <h2>Двухуровневый аудит (L1 vs L3)</h2>
            <div class="tree-meta">Покрытие доказательства: <b>${twoLevel.coverage}</b> | согласованность: <b>${twoLevel.agreement}</b> | вердикт: <span class="badge ${twoLevel.verdict === "COHERENT" ? "badge-ok" : "badge-warning"}">${twoLevel.verdict}</span></div>
            ${twoLevel.missing_in_resonance && twoLevel.missing_in_resonance.length ? `<div class="tree-meta">Узлы вывода вне резонанса: <b>${escapeHtml(twoLevel.missing_in_resonance.join(", "))}</b></div>` : ""}
            ${twoLevel.extra_in_resonance && twoLevel.extra_in_resonance.length ? `<div class="tree-meta">Резонанс вне вывода: <b>${escapeHtml(twoLevel.extra_in_resonance.slice(0, 5).join(", "))}</b></div>` : ""}
        </div>` : "";

    const stepsHtml = tree.inference_steps.map((s, i) => {
        const sem = (s.semantic_interpretation || []).map(x =>
            `<li><code>${escapeHtml(x.subject)}</code> — ${escapeHtml(x.predicate)} — <code>${escapeHtml(x.object)}</code> ⇒ ${escapeHtml(x.meaning)}</li>`
        ).join("");
        const ev = (s.evidence || []).map(e => `<li>${escapeHtml(e)}</li>`).join("");
        return `
            <div class="message-text" style="padding:10px;background:var(--bg);border-radius:8px;margin-bottom:10px">
                <b>Шаг ${i + 1}:</b> ${escapeHtml(s.path.join(" → "))}<br>
                <span style="color:var(--text-dim);font-size:13px">
                    Вес: ${s.cumulative_weight} | Когерентность R: ${s.phase_order_param}<br>
                    Правило: ${escapeHtml(s.policy_rule)} | Вердикт: <span class="badge ${s.compliance_verdict === "VIOLATION" ? "badge-violation" : "badge-ok"}">${s.compliance_verdict}</span>
                </span>
                ${sem ? `<div style="margin-top:6px"><b>Семантика:</b><ul style="margin:4px 0 0 18px">${sem}</ul></div>` : ""}
                ${ev ? `<div style="margin-top:6px"><b>Evidence:</b><ul style="margin:4px 0 0 18px">${ev}</ul></div>` : ""}
            </div>`;
    }).join("");

    return `
        <div class="panel">
            <h2>Decision-Grade Provenance Пакет</h2>
            <div class="tree-meta" style="margin:6px 0">Запрос: <b>${escapeHtml(pkg.query)}</b></div>
            <div class="tree-meta" style="margin:6px 0">Итоговый вердикт: <span class="badge ${cls}">${verdict}</span></div>
            ${resonance !== undefined && resonance !== null ? `
                <div class="tree-meta" style="margin:6px 0">
                    Осцилляторный резонанс S0: <b>R = ${resonance}</b>
                    ${windowSize ? `| активное окно: <b>${windowSize}</b> узлов` : ""}
                </div>` : ""}
            <h2 style="margin-top:16px">Криптографический хэш (SHA-256)</h2>
            <div class="hash-box">${pkg.decision_grade_ledger_hash}</div>
            ${causalHtml}
            ${twoLevelHtml}
            <h2 style="margin-top:16px">Дерево вывода (${tree.inference_steps.length} шагов)</h2>
            ${stepsHtml}
        </div>`;
}

/* ===== Глобальный показ ошибок ===== */
window.addEventListener("error", e => {
    try {
        const el = document.getElementById("api-status");
        if (el) {
            el.classList.remove("online", "offline");
            el.classList.add("offline");
            el.innerHTML = `<span class="pulse"></span> JS: ${escapeHtml(errText(e.message || e.error))}`;
        }
    } catch (_) {}
});

/* ===== Status ===== */
function setApiStatus(online, msg) {
    const el = document.getElementById("api-status");
    el.classList.remove("online", "offline");
    el.classList.add(online ? "online" : "offline");
    el.innerHTML = `<span class="pulse"></span> ${online ? "API: онлайн" : "API: офлайн " + (msg ? "(" + escapeHtml(msg) + ")" : "")}`;
}

/* ===== Init ===== */
loadGraphState();
