"""Gamified interactive rating app for Milestone 3 qualitative evaluation (eval/results/rating_sheet_*.csv).

Run from the repository root:
    python eval/rate_ui.py
    python eval/rate_ui.py --tag baseline --port 8510

Serves a local web UI that displays each question and its blind model answers (A-D) one by one
with keyboard shortcuts, lap/sector progress, XP & streaks, and writes every rating directly back
to eval/results/rating_sheet_<tag>.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "eval" / "results"
FILE_LOCK = threading.Lock()

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PIT WALL · Blind Rating Grand Prix</title>
  <style>
    :root {
      --bg: #0b0e14;
      --panel: #121722;
      --card: #181f2e;
      --card-2: #1e2638;
      --border: #2a344a;
      --text: #f3f5f8;
      --muted: #9aa5b8;
      --red: #e10600;
      --red-soft: rgba(225, 6, 0, 0.16);
      --green: #3ddc84;
      --green-soft: rgba(61, 220, 132, 0.14);
      --amber: #ffb800;
      --amber-soft: rgba(255, 184, 0, 0.14);
      --cyan: #27f4d2;
      --cyan-soft: rgba(39, 244, 210, 0.13);
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      --sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: radial-gradient(circle at top right, rgba(225, 6, 0, 0.08), transparent 38%), var(--bg);
      color: var(--text);
      font-family: var(--sans);
      line-height: 1.5;
      min-height: 100vh;
    }
    .wrap { max-width: 1060px; margin: 0 auto; padding: 18px 18px 48px; }
    header {
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
      gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border);
    }
    .brand { display: flex; align-items: center; gap: 10px; }
    .dot { width: 11px; height: 11px; border-radius: 50%; background: var(--red); box-shadow: 0 0 12px var(--red); }
    h1 { font-size: 18px; margin: 0; letter-spacing: 0.02em; }
    .sub { font-size: 12px; color: var(--muted); font-family: var(--mono); }
    .hud { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .pill {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 6px 10px; border-radius: 999px; font-size: 12px; font-family: var(--mono);
      background: var(--panel); border: 1px solid var(--border); color: var(--text);
    }
    .pill.ok { border-color: rgba(61,220,132,0.45); color: var(--green); background: var(--green-soft); }
    .pill.err { border-color: rgba(225,6,0,0.6); color: #ff6b66; background: var(--red-soft); }
    .pill.xp { border-color: rgba(255,184,0,0.45); color: var(--amber); background: var(--amber-soft); }
    .pill.streak { border-color: rgba(39,244,210,0.4); color: var(--cyan); background: var(--cyan-soft); }

    .controls {
      margin-top: 14px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 10px 14px;
    }
    .seg { display: inline-flex; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 2px; gap: 2px; }
    .seg button {
      border: none; background: transparent; color: var(--muted); padding: 6px 12px; border-radius: 6px;
      font-size: 12px; font-weight: 600; cursor: pointer; transition: 0.15s;
    }
    .seg button.active { background: var(--red); color: #fff; }
    .ctrl-group { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    select, button.btn {
      background: var(--card); color: var(--text); border: 1px solid var(--border);
      border-radius: 7px; padding: 6px 11px; font-size: 12px; cursor: pointer; font-weight: 600;
    }
    button.btn:hover { border-color: var(--muted); }
    button.btn.primary { background: var(--red); border-color: var(--red); color: #fff; }
    label.chk { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--muted); cursor: pointer; }
    input[type="checkbox"] { accent-color: var(--red); }

    .track-card {
      margin-top: 14px; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
    }
    .track-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-size: 12px; margin-bottom: 8px; }
    .progress-bar { height: 8px; background: var(--bg); border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }
    .progress-fill { height: 100%; width: 0%; background: linear-gradient(90deg, var(--red), var(--amber), var(--green)); transition: width 0.25s ease; }
    .lap-strip { display: grid; grid-template-columns: repeat(auto-fill, minmax(18px, 1fr)); gap: 4px; margin-top: 10px; }
    .lap-pip {
      height: 10px; border-radius: 3px; background: var(--bg); border: 1px solid var(--border); cursor: pointer;
      transition: transform 0.1s;
    }
    .lap-pip:hover { transform: scaleY(1.3); }
    .lap-pip.partial { background: var(--amber); border-color: var(--amber); }
    .lap-pip.done { background: var(--green); border-color: var(--green); }
    .lap-pip.current { outline: 2px solid #fff; outline-offset: 1px; }

    .arena { margin-top: 16px; display: grid; grid-template-columns: 1fr; gap: 14px; }
    @media (min-width: 900px) { .arena.with-rubric { grid-template-columns: 1fr 300px; align-items: start; } }

    .q-card {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px;
      border-left: 4px solid var(--red);
    }
    .q-meta { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; }
    .badge {
      font-family: var(--mono); font-size: 11px; padding: 3px 8px; border-radius: 6px;
      background: var(--bg); border: 1px solid var(--border); color: var(--cyan);
    }
    .q-text { font-size: 19px; font-weight: 700; margin: 0; color: #fff; }
    .sectors { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
    .sector-btn {
      flex: 1 1 110px; display: flex; align-items: center; justify-content: space-between;
      padding: 8px 11px; border-radius: 8px; border: 1px solid var(--border); background: var(--panel);
      color: var(--muted); font-size: 12px; font-family: var(--mono); cursor: pointer; transition: 0.15s;
    }
    .sector-btn.active { border-color: #fff; color: #fff; background: var(--card-2); }
    .sector-btn.rated { border-color: rgba(61,220,132,0.5); color: var(--green); }

    .a-card {
      margin-top: 12px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px;
      position: relative; transition: border-color 0.2s, transform 0.15s;
    }
    .a-card.flash { border-color: var(--green); }
    .a-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
    .sys-tag {
      font-family: var(--mono); font-size: 13px; font-weight: 700; padding: 4px 10px; border-radius: 6px;
      background: var(--red-soft); color: #ff8a86; border: 1px solid rgba(225,6,0,0.4);
    }
    .a-body {
      font-size: 16px; line-height: 1.65; color: var(--text); background: var(--bg);
      border: 1px solid var(--border); border-radius: 9px; padding: 14px 16px; white-space: pre-wrap;
    }

    .rate-grid { margin-top: 16px; display: grid; gap: 14px; }
    .rate-label { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 8px; display: flex; justify-content: space-between; }
    .fluency-row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }
    @media (max-width: 620px) { .fluency-row { grid-template-columns: 1fr; } }
    .f-btn {
      text-align: left; padding: 10px 10px; border-radius: 9px; border: 1px solid var(--border);
      background: var(--panel); color: var(--text); cursor: pointer; transition: 0.12s;
    }
    .f-btn:hover { border-color: var(--muted); transform: translateY(-1px); }
    .f-btn.selected { background: rgba(61,220,132,0.16); border-color: var(--green); box-shadow: 0 0 0 1px var(--green) inset; }
    .f-num { font-family: var(--mono); font-size: 16px; font-weight: 800; display: flex; justify-content: space-between; }
    .f-desc { font-size: 11px; color: var(--muted); margin-top: 3px; line-height: 1.3; }

    .causal-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .c-btn {
      padding: 11px 14px; border-radius: 9px; border: 1px solid var(--border); background: var(--panel);
      color: var(--text); cursor: pointer; font-size: 13px; font-weight: 600; display: flex; justify-content: space-between; align-items: center;
    }
    .c-btn:hover { border-color: var(--muted); }
    .c-btn.sel-n { background: var(--green-soft); border-color: var(--green); color: var(--green); }
    .c-btn.sel-y { background: var(--amber-soft); border-color: var(--amber); color: var(--amber); }

    .notes-row { display: flex; gap: 8px; align-items: center; }
    .notes-row input {
      flex: 1; background: var(--bg); color: var(--text); border: 1px solid var(--border);
      border-radius: 8px; padding: 8px 11px; font-size: 13px;
    }

    .nav-bar { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); }
    .rubric-box {
      background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px; font-size: 12px;
    }
    .rubric-box h3 { margin: 0 0 8px; font-size: 13px; color: #fff; }
    .rubric-box ul { margin: 0; padding-left: 16px; color: var(--muted); space-y: 6px; }
    .rubric-box li { margin-bottom: 6px; }
    kbd {
      font-family: var(--mono); font-size: 11px; padding: 1px 5px; border-radius: 4px;
      background: var(--bg); border: 1px solid var(--border); color: var(--muted);
    }
    .toast {
      position: fixed; bottom: 18px; right: 18px; background: var(--card-2); border: 1px solid var(--green);
      color: var(--text); padding: 10px 14px; border-radius: 10px; font-size: 13px; font-weight: 600;
      box-shadow: 0 10px 30px rgba(0,0,0,0.5); opacity: 0; transform: translateY(10px); transition: 0.2s; pointer-events: none;
    }
    .toast.show { opacity: 1; transform: translateY(0); }
    .banner {
      margin-top: 12px; padding: 10px 14px; border-radius: 8px; font-size: 13px;
      background: var(--red-soft); border: 1px solid var(--red); color: #ffb4b0; display: none;
    }
    .banner.show { display: block; }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="brand">
        <span class="dot"></span>
        <div>
          <h1>PIT WALL · Blind Rating Grand Prix</h1>
          <div class="sub" id="csvLabel">loading...</div>
        </div>
      </div>
      <div class="hud">
        <span class="pill xp" id="xpPill">0 XP · Rookie</span>
        <span class="pill streak" id="streakPill">🔥 0x streak</span>
        <span class="pill ok" id="savePill">Synced</span>
      </div>
    </header>

    <div class="banner" id="errorBanner"></div>

    <section class="controls">
      <div class="ctrl-group">
        <div class="seg" id="raterSeg">
          <button type="button" data-rater="1" class="active">Rater 1</button>
          <button type="button" data-rater="2">Rater 2</button>
        </div>
        <select id="filterSelect" title="Filter questions">
          <option value="all">All questions</option>
          <option value="unrated">Unrated only</option>
        </select>
        <button type="button" class="btn primary" id="nextUnratedBtn">Next Unrated ⏭</button>
      </div>
      <div class="ctrl-group">
        <label class="chk"><input type="checkbox" id="autoAdvanceChk" checked /> Auto-advance on rating</label>
        <button type="button" class="btn" id="toggleRubricBtn">Hide Guide</button>
      </div>
    </section>

    <section class="track-card">
      <div class="track-top">
        <span id="progressText" class="sub">0 / 0 answers rated</span>
        <span id="lapStatus" class="sub">Lap 1 / 36</span>
      </div>
      <div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
      <div class="lap-strip" id="lapStrip" title="Click any lap to jump"></div>
    </section>

    <main class="arena with-rubric" id="arena">
      <div>
        <div class="q-card">
          <div class="q-meta">
            <span class="badge" id="qIntent">—</span>
            <span class="sub" id="qCounter">Question 1</span>
          </div>
          <p class="q-text" id="qText">Loading...</p>
          <div class="sectors" id="sectorTabs"></div>
        </div>

        <div class="a-card" id="answerCard">
          <div class="a-head">
            <span class="sys-tag" id="sysTag">SYSTEM A</span>
            <span class="sub" id="itemStatus">Not rated yet</span>
          </div>
          <div class="a-body" id="aText"></div>

          <div class="rate-grid">
            <div>
              <div class="rate-label">
                <span>1. Fluency Score (1–5)</span>
                <span class="sub">Keys: <kbd>1</kbd>–<kbd>5</kbd></span>
              </div>
              <div class="fluency-row" id="fluencyRow"></div>
            </div>

            <div>
              <div class="rate-label">
                <span>2. Causal Language?</span>
                <span class="sub">Keys: <kbd>N</kbd> or <kbd>Y</kbd></span>
              </div>
              <div class="causal-row" id="causalRow">
                <button type="button" class="c-btn" data-causal="N">
                  <span>✅ N — No causal claim</span><kbd>N</kbd>
                </button>
                <button type="button" class="c-btn" data-causal="Y">
                  <span>⚠️ Y — Claims cause</span><kbd>Y</kbd>
                </button>
              </div>
            </div>

            <div>
              <div class="rate-label">
                <span>3. Optional Note</span>
                <span class="sub">Shared CSV `notes` column</span>
              </div>
              <div class="notes-row">
                <input id="noteInput" type="text" placeholder="Optional note (e.g., typo, stiff phrasing, causal claim)..." />
                <button type="button" class="btn" id="saveNoteBtn">Save Note</button>
              </div>
            </div>
          </div>

          <div class="nav-bar">
            <button type="button" class="btn" id="prevBtn">← Prev (<kbd>←</kbd>)</button>
            <span class="sub">Blind rating: model names stay hidden</span>
            <button type="button" class="btn primary" id="nextBtn">Next (<kbd>→</kbd>) →</button>
          </div>
        </div>
      </div>

      <aside class="rubric-box" id="rubricBox">
        <h3>Pit-Wall Rating Guide</h3>
        <ul>
          <li><b>5 · Natural:</b> Clear, well ordered; reads like a knowledgeable person.</li>
          <li><b>4 · Clear:</b> Small awkwardness (repetition, stiff wording).</li>
          <li><b>3 · Clumsy:</b> Understandable, but padded or awkward.</li>
          <li><b>2 · Hard to follow:</b> Badly ordered or partly ungrammatical.</li>
          <li><b>1 · Unreadable:</b> Broken or does not answer the question.</li>
        </ul>
        <hr style="border:none;border-top:1px solid var(--border);margin:10px 0;">
        <h3>Causal Flag (Y / N)</h3>
        <p style="color:var(--muted);margin:0 0 8px;">Mark <b>Y</b> only when an answer treats a stat as the <i>cause</i> of a result (e.g. <i>"he won because of pole"</i>, <i>"grid caused the podium"</i>).</p>
        <p style="color:var(--muted);margin:0;"><b>Tip:</b> Use <kbd>1</kbd>–<kbd>5</kbd> then <kbd>N</kbd>/<kbd>Y</kbd> to fly through sectors in seconds. Every click writes directly to the CSV.</p>
      </aside>
    </main>
  </div>
  <div class="toast" id="toast"></div>

  <script>
    const FLUENCY_OPTIONS = [
      { v: 1, title: "Unreadable", desc: "Broken or off-question" },
      { v: 2, title: "Hard to follow", desc: "Bad order / grammar" },
      { v: 3, title: "Clumsy", desc: "Understandable, padded" },
      { v: 4, title: "Clear", desc: "Minor stiffness" },
      { v: 5, title: "Natural", desc: "Knowledgeable & crisp" },
    ];
    const RANKS = [
      [0, "Rookie Mechanic"], [100, "Trackside Analyst"], [300, "Race Engineer"],
      [600, "Chief Strategist"], [1000, "Pit Wall Legend"]
    ];

    let rows = [];
    let groups = []; // [{id, intent, question, items: [rowIndex...]}]
    let rater = 1;
    let groupIdx = 0;
    let itemOffset = 0; // 0..3 inside group
    let xp = 0;
    let streak = 0;
    let ratedSession = new Set();
    let advanceTimer = null;

    const fKey = () => `rater${rater}_fluency`;
    const cKey = () => `rater${rater}_causal`;

    function isRated(row) {
      const f = String(row[fKey()] ?? "").trim();
      const c = String(row[cKey()] ?? "").trim().toUpperCase();
      return ["1","2","3","4","5"].includes(f) && (c === "Y" || c === "N");
    }

    function showToast(msg) {
      const t = document.getElementById("toast");
      t.textContent = msg;
      t.classList.add("show");
      setTimeout(() => t.classList.remove("show"), 1900);
    }

    function setBanner(msg) {
      const b = document.getElementById("errorBanner");
      if (msg) { b.textContent = msg; b.classList.add("show"); }
      else { b.classList.remove("show"); }
    }

    function rankFor(points) {
      let label = RANKS[0][1];
      for (const [min, name] of RANKS) if (points >= min) label = name;
      return label;
    }

    function updateHUD() {
      const total = rows.length;
      const done = rows.filter(isRated).length;
      const pct = total ? Math.round((100 * done) / total) : 0;
      document.getElementById("progressText").textContent = `${done} / ${total} answers rated (${pct}%) · Rater ${rater}`;
      document.getElementById("progressFill").style.width = `${pct}%`;
      document.getElementById("lapStatus").textContent = `Lap ${groupIdx + 1} / ${groups.length} · Sector ${itemOffset + 1}/${groups[groupIdx]?.items.length || 0}`;
      document.getElementById("xpPill").textContent = `${xp} XP · ${rankFor(xp)}`;
      document.getElementById("streakPill").textContent = `🔥 ${streak}x streak`;
      renderLapStrip();
    }

    function renderLapStrip() {
      const strip = document.getElementById("lapStrip");
      strip.innerHTML = groups.map((g, idx) => {
        const count = g.items.filter(i => isRated(rows[i])).length;
        const cls = count === g.items.length ? "done" : (count > 0 ? "partial" : "");
        const cur = idx === groupIdx ? "current" : "";
        return `<div class="lap-pip ${cls} ${cur}" data-g="${idx}" title="Lap ${idx+1} (Q#${g.id}): ${count}/${g.items.length}"></div>`;
      }).join("");
    }

    function buildGroups() {
      const map = new Map();
      rows.forEach((r, idx) => {
        if (!map.has(r.id)) map.set(r.id, { id: r.id, intent: r.intent, question: r.question, items: [] });
        map.get(r.id).items.push(idx);
      });
      groups = Array.from(map.values());
    }

    function renderFluencyButtons(currentVal) {
      const wrap = document.getElementById("fluencyRow");
      wrap.innerHTML = FLUENCY_OPTIONS.map(o => `
        <button type="button" class="f-btn ${String(currentVal) === String(o.v) ? "selected" : ""}" data-f="${o.v}">
          <div class="f-num"><span>${o.v}</span><kbd>${o.v}</kbd></div>
          <div style="font-size:12px;font-weight:700;margin-top:2px;">${o.title}</div>
          <div class="f-desc">${o.desc}</div>
        </button>
      `).join("");
    }

    function renderCurrent() {
      if (!groups.length) return;
      const g = groups[groupIdx];
      const rowIdx = g.items[itemOffset];
      const row = rows[rowIdx];

      document.getElementById("qIntent").textContent = `Q#${g.id} · ${g.intent}`;
      document.getElementById("qCounter").textContent = `Lap ${groupIdx + 1} of ${groups.length}`;
      document.getElementById("qText").textContent = g.question;

      document.getElementById("sectorTabs").innerHTML = g.items.map((idx, pos) => {
        const r = rows[idx];
        const done = isRated(r);
        return `<button type="button" class="sector-btn ${pos === itemOffset ? "active" : ""} ${done ? "rated" : ""}" data-pos="${pos}">
          <span>System ${r.system}</span><span>${done ? "✓" : "○"}</span>
        </button>`;
      }).join("");

      document.getElementById("sysTag").textContent = `SYSTEM ${row.system}`;
      document.getElementById("aText").textContent = row.answer;
      document.getElementById("noteInput").value = row.notes || "";

      const fVal = String(row[fKey()] ?? "").trim();
      const cVal = String(row[cKey()] ?? "").trim().toUpperCase();
      document.getElementById("itemStatus").textContent = isRated(row) ? `Rated: ${fVal}/5 · Causal ${cVal}` : "Needs fluency & causal";
      renderFluencyButtons(fVal);

      document.querySelectorAll("#causalRow .c-btn").forEach(btn => {
        btn.classList.remove("sel-n", "sel-y");
        if (btn.dataset.causal === cVal) {
          btn.classList.add(cVal === "N" ? "sel-n" : "sel-y");
        }
      });

      updateHUD();
    }

    async function persistRow(rowIdx) {
      const r = rows[rowIdx];
      const pill = document.getElementById("savePill");
      pill.textContent = "Saving...";
      pill.className = "pill";
      try {
        const res = await fetch("/api/rate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            row_index: rowIdx,
            id: r.id,
            system: r.system,
            rater1_fluency: r.rater1_fluency,
            rater2_fluency: r.rater2_fluency,
            rater1_causal: r.rater1_causal,
            rater2_causal: r.rater2_causal,
            notes: r.notes
          })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Save failed");
        pill.textContent = `Saved to CSV ✓ (${data.saved_at})`;
        pill.className = "pill ok";
        setBanner("");
        return true;
      } catch (err) {
        pill.textContent = "Save failed";
        pill.className = "pill err";
        setBanner(err.message);
        return false;
      }
    }

    function step(delta) {
      const g = groups[groupIdx];
      let nextItem = itemOffset + delta;
      let nextGroup = groupIdx;
      if (nextItem >= g.items.length) {
        if (nextGroup + 1 < groups.length) { nextGroup++; nextItem = 0; }
        else { showToast("🏁 Checkered flag! End of sheet."); return; }
      } else if (nextItem < 0) {
        if (nextGroup > 0) { nextGroup--; nextItem = groups[nextGroup].items.length - 1; }
        else return;
      }
      if (document.getElementById("filterSelect").value === "unrated") {
        jumpNextUnrated(delta >= 0 ? 1 : -1, true);
        return;
      }
      groupIdx = nextGroup;
      itemOffset = nextItem;
      renderCurrent();
    }

    function jumpNextUnrated(dir = 1, skipCurrent = false) {
      const total = rows.length;
      const curFlat = groups[groupIdx].items[itemOffset];
      for (let stepOffset = skipCurrent ? 1 : 0; stepOffset < total; stepOffset++) {
        const idx = (curFlat + dir * stepOffset + total) % total;
        if (!isRated(rows[idx])) {
          for (let gi = 0; gi < groups.length; gi++) {
            const pos = groups[gi].items.indexOf(idx);
            if (pos !== -1) { groupIdx = gi; itemOffset = pos; renderCurrent(); return true; }
          }
        }
      }
      showToast("🏆 All 144 answers rated for Rater " + rater + "!");
      return false;
    }

    async function applyRating({ fluency, causal }) {
      clearTimeout(advanceTimer);
      const g = groups[groupIdx];
      const rowIdx = g.items[itemOffset];
      const wasDone = isRated(rows[rowIdx]);
      if (fluency !== undefined) rows[rowIdx][fKey()] = String(fluency);
      if (causal !== undefined) rows[rowIdx][cKey()] = causal;

      const nowDone = isRated(rows[rowIdx]);
      const card = document.getElementById("answerCard");
      if (nowDone && !wasDone && !ratedSession.has(`${rater}:${rowIdx}`)) {
        ratedSession.add(`${rater}:${rowIdx}`);
        streak += 1;
        xp += 10 + Math.min(streak, 10) * 2;
        card.classList.add("flash");
        setTimeout(() => card.classList.remove("flash"), 300);
        if (g.items.every(i => isRated(rows[i]))) {
          xp += 25;
          showToast(`🏁 Lap ${groupIdx + 1} complete! +25 XP bonus`);
        }
      }
      renderCurrent();
      const ok = await persistRow(rowIdx);
      if (ok && nowDone && document.getElementById("autoAdvanceChk").checked) {
        advanceTimer = setTimeout(() => {
          const filter = document.getElementById("filterSelect").value;
          if (filter === "unrated") jumpNextUnrated(1, true);
          else step(1);
        }, 230);
      }
    }

    async function init() {
      const res = await fetch("/api/data");
      const data = await res.json();
      rows = data.rows;
      document.getElementById("csvLabel").textContent = data.csv_path;
      buildGroups();
      if (!jumpNextUnrated(1, false)) renderCurrent();
    }

    // Event bindings
    document.getElementById("fluencyRow").addEventListener("click", e => {
      const btn = e.target.closest(".f-btn");
      if (btn) applyRating({ fluency: btn.dataset.f });
    });
    document.getElementById("causalRow").addEventListener("click", e => {
      const btn = e.target.closest(".c-btn");
      if (btn) applyRating({ causal: btn.dataset.causal });
    });
    document.getElementById("sectorTabs").addEventListener("click", e => {
      const btn = e.target.closest(".sector-btn");
      if (btn) { itemOffset = Number(btn.dataset.pos); renderCurrent(); }
    });
    document.getElementById("lapStrip").addEventListener("click", e => {
      const pip = e.target.closest(".lap-pip");
      if (pip) { groupIdx = Number(pip.dataset.g); itemOffset = 0; renderCurrent(); }
    });
    document.getElementById("raterSeg").addEventListener("click", e => {
      const btn = e.target.closest("button");
      if (!btn) return;
      rater = Number(btn.dataset.rater);
      document.querySelectorAll("#raterSeg button").forEach(b => b.classList.toggle("active", b === btn));
      streak = 0;
      if (!jumpNextUnrated(1, false)) renderCurrent();
    });
    document.getElementById("nextUnratedBtn").addEventListener("click", () => jumpNextUnrated(1, true));
    document.getElementById("prevBtn").addEventListener("click", () => step(-1));
    document.getElementById("nextBtn").addEventListener("click", () => step(1));
    document.getElementById("saveNoteBtn").addEventListener("click", async () => {
      const rowIdx = groups[groupIdx].items[itemOffset];
      rows[rowIdx].notes = document.getElementById("noteInput").value;
      if (await persistRow(rowIdx)) showToast("Note saved to CSV");
    });
    document.getElementById("toggleRubricBtn").addEventListener("click", () => {
      const box = document.getElementById("rubricBox");
      const arena = document.getElementById("arena");
      const hidden = box.style.display === "none";
      box.style.display = hidden ? "block" : "none";
      arena.classList.toggle("with-rubric", hidden);
      document.getElementById("toggleRubricBtn").textContent = hidden ? "Hide Guide" : "Show Guide";
    });

    document.addEventListener("keydown", e => {
      if (document.activeElement && ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
      if (["1","2","3","4","5"].includes(e.key)) { e.preventDefault(); applyRating({ fluency: e.key }); }
      else if (e.key.toLowerCase() === "n") { e.preventDefault(); applyRating({ causal: "N" }); }
      else if (e.key.toLowerCase() === "y") { e.preventDefault(); applyRating({ causal: "Y" }); }
      else if (e.key === "ArrowRight") { e.preventDefault(); step(1); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); }
    });

    init();
  </script>
</body>
</html>
"""


def load_rows(csv_path: Path) -> tuple[list[str], list[dict]]:
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    return fieldnames, rows


def write_rows(csv_path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".rating_", suffix=".csv", dir=str(csv_path.parent))
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_name, csv_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def make_handler(csv_path: Path):
    class RatingHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = HTML_PAGE.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/data":
                with FILE_LOCK:
                    _, rows = load_rows(csv_path)
                self._send_json(HTTPStatus.OK, {
                    "csv_path": str(csv_path.relative_to(ROOT)).replace("\\", "/"),
                    "rows": rows,
                })
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api/rate":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            idx = int(payload["row_index"])
            with FILE_LOCK:
                fieldnames, rows = load_rows(csv_path)
                if not (0 <= idx < len(rows)):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"row_index {idx} out of range"})
                    return
                row = rows[idx]
                if str(row["id"]) != str(payload["id"]) or row["system"] != payload["system"]:
                    self._send_json(HTTPStatus.CONFLICT, {"error": "CSV changed externally; reload page."})
                    return
                for col in ("rater1_fluency", "rater2_fluency", "rater1_causal", "rater2_causal", "notes"):
                    if col in payload and payload[col] is not None:
                        row[col] = str(payload[col])
                try:
                    write_rows(csv_path, fieldnames, rows)
                except PermissionError:
                    self._send_json(
                        HTTPStatus.CONFLICT,
                        {"error": f"{csv_path.name} is locked by another program (close Excel/LibreOffice and retry)."},
                    )
                    return
            import time
            self._send_json(HTTPStatus.OK, {"ok": True, "saved_at": time.strftime("%H:%M:%S")})

        def log_message(self, format: str, *args) -> None:  # noqa: A002 - keep terminal clean
            return

    return RatingHandler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tag", default="baseline", help="rating sheet tag (default: baseline)")
    parser.add_argument("--port", type=int, default=8510, help="local port (default: 8510)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    args = parser.parse_args()

    csv_path = RESULTS_DIR / f"rating_sheet_{args.tag}.csv"
    if not csv_path.exists():
        print(f"Missing {csv_path}. Run `python eval/rating_sheet.py --tag {args.tag}` first.")
        return 1

    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(csv_path))
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Serving {csv_path.relative_to(ROOT)} at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
