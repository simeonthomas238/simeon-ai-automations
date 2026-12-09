#!/usr/bin/env python3
"""Render data.json into a self-contained index.html for frame.clearme.com."""
import json
import pathlib
import sys

DIR = pathlib.Path(__file__).resolve().parent
data = json.loads((DIR / (sys.argv[1] if len(sys.argv) > 1 else "data.json")).read_text())
out = DIR / (sys.argv[2] if len(sys.argv) > 2 else "index.html")

repo_lines = [l for l in (DIR / "repos.txt").read_text().splitlines() if l.strip()]
targets = [l.split("|")[0] for l in repo_lines]

payload = json.dumps({"fetchedAt": data["fetchedAt"], "repos": data["repos"], "targets": targets},
                     separators=(",", ":"))

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SP-4068 - Vulnerability counts by repo</title>
<style>
  :root {
    color-scheme: light;
    --page:           #f9f9f7;
    --surface-1:      #fcfcfb;
    --text-primary:   #0b0b0b;
    --text-secondary: #52514e;
    --text-muted:     #898781;
    --gridline:       #e1e0d9;
    --baseline:       #c3c2b7;
    --border:         rgba(11,11,11,0.10);
    --sev-critical:   #d03b3b;
    --sev-high:       #ec835a;
    --sev-medium:     #fab219;
    --sev-low:        #898781;
    --track:          rgba(11,11,11,0.055);
  }
  @media (prefers-color-scheme: dark) {
    :root:where(:not([data-theme="light"])) {
      color-scheme: dark;
      --page:           #0d0d0d;
      --surface-1:      #1a1a19;
      --text-primary:   #ffffff;
      --text-secondary: #c3c2b7;
      --text-muted:     #898781;
      --gridline:       #2c2c2a;
      --baseline:       #383835;
      --border:         rgba(255,255,255,0.10);
      --track:          rgba(255,255,255,0.07);
    }
  }
  :root[data-theme="dark"] {
    color-scheme: dark;
    --page:           #0d0d0d;
    --surface-1:      #1a1a19;
    --text-primary:   #ffffff;
    --text-secondary: #c3c2b7;
    --text-muted:     #898781;
    --gridline:       #2c2c2a;
    --baseline:       #383835;
    --border:         rgba(255,255,255,0.10);
    --track:          rgba(255,255,255,0.07);
  }

  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    background: var(--page);
    color: var(--text-primary);
    -webkit-font-smoothing: antialiased;
  }
  .viz-root { background: var(--page); color: var(--text-primary);
              min-height: 100vh; padding: 28px 22px 56px; }
  .wrap { max-width: 1180px; margin: 0 auto; }

  header.top { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 16px; margin-bottom: 22px; }
  header.top .titles { flex: 1 1 320px; min-width: 260px; }
  h1 { font-size: 21px; font-weight: 600; letter-spacing: -0.01em; margin: 0 0 5px; }
  .sub { font-size: 13px; color: var(--text-secondary); margin: 0; line-height: 1.5; }
  .sub a { color: var(--text-secondary); text-decoration: underline; text-underline-offset: 2px; }
  .controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .stamp { font-size: 12px; color: var(--text-muted); font-variant-numeric: tabular-nums; }

  button {
    font: inherit; font-size: 13px; color: var(--text-primary);
    background: var(--surface-1); border: 1px solid var(--border);
    border-radius: 7px; padding: 7px 12px; cursor: pointer; min-height: 32px;
    display: inline-flex; align-items: center; gap: 6px;
  }
  button:hover { border-color: var(--baseline); }
  button:focus-visible { outline: 2px solid var(--sev-critical); outline-offset: 2px; }
  button[disabled] { opacity: 0.55; cursor: default; }
  button.primary { border-color: var(--baseline); font-weight: 550; }
  #refresh { min-width: 132px; justify-content: center; }
  #rlabel { font-variant-numeric: tabular-nums; }
  .spin { width: 12px; height: 12px; border: 2px solid var(--text-secondary);
          border-top-color: transparent;
          border-radius: 50%; animation: sp 0.7s linear infinite; display: none; }
  @keyframes sp { to { transform: rotate(360deg); } }
  .busy .spin { display: inline-block; }
  .refreshing .grid, .refreshing .tiles { opacity: 0.55; transition: opacity 0.15s; }

  .card { background: var(--surface-1); border: 1px solid var(--border); border-radius: 11px; }

  .sevbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 14px; }
  .sevbar .blabel { font-size: 12px; color: var(--text-secondary); }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .chip { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-size: 12px;
          padding: 5px 10px; border-radius: 999px; cursor: pointer;
          background: var(--surface-1); border: 1px solid var(--border);
          color: var(--text-primary); }
  .chip .glyph { font-size: 9px; line-height: 1; }
  .chip .n { font-variant-numeric: tabular-nums; color: var(--text-muted); }
  .chip[aria-pressed="false"] { color: var(--text-muted); border-style: dashed; }
  .chip[aria-pressed="false"] .glyph { opacity: 0.35; }
  .chip[aria-pressed="false"] .lbl { text-decoration: line-through; }
  .chip:hover { border-color: var(--baseline); }
  .chip:focus-visible { outline: 2px solid var(--sev-critical); outline-offset: 2px; }
  .sevnote { font-size: 12px; color: var(--text-muted); }

  .tiles { display: grid; gap: 12px; margin-bottom: 22px;
           grid-template-columns: 1.35fr repeat(var(--ntiles, 4), minmax(0, 1fr)); }
  @media (max-width: 900px) { .tiles { grid-template-columns: 1fr 1fr; } }
  .tile { padding: 15px 16px 14px; }
  .tile .label { font-size: 12px; color: var(--text-secondary); display: flex; align-items: center; gap: 7px; }
  .tile .glyph { font-size: 10px; line-height: 1; }
  .tile .value { font-size: 30px; font-weight: 600; letter-spacing: -0.02em; margin-top: 7px; line-height: 1; }
  .tile .foot { font-size: 11px; color: var(--text-muted); margin-top: 6px;
                overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tile.hero .value { font-size: 50px; letter-spacing: -0.03em; }

  .grid { display: grid; grid-template-columns: 1fr; gap: 12px; margin-bottom: 22px; }
  .panel { padding: 15px 16px 12px; }
  .panel h2 { font-size: 13px; font-weight: 600; margin: 0 0 2px; display: flex; align-items: center; gap: 7px; }
  .panel .phint { font-size: 11px; color: var(--text-muted); margin: 0 0 11px; }
  .scalenote { border-left: 2px solid var(--gridline); padding-left: 9px; }
  .scalenote b { color: var(--text-secondary); font-weight: 550; }
  .rows { display: flex; flex-direction: column; }
  .row { display: grid; grid-template-columns: 196px 1fr 34px; align-items: center;
         gap: 9px; height: 26px; position: relative; cursor: default; }
  @media (max-width: 520px) { .row { grid-template-columns: 108px 1fr 30px; } }
  .row:hover .track { background: var(--gridline); }
  .rname { font-size: 11.5px; color: var(--text-secondary); overflow: hidden;
           text-overflow: ellipsis; white-space: nowrap; }
  .track { height: 10px; background: var(--track); border-radius: 2px; position: relative; }
  .bar { height: 10px; border-radius: 0 4px 4px 0; position: absolute; left: 0; top: 0; min-width: 2px; }
  .rval { font-size: 11.5px; font-variant-numeric: tabular-nums; text-align: right; color: var(--text-primary); }
  .empty { font-size: 12px; color: var(--text-muted); padding: 10px 0 14px; }

  .repochart { padding: 15px 16px 12px; }
  .legend { display: flex; gap: 15px; flex-wrap: wrap; margin: 0 0 13px; }
  .legend .li { display: inline-flex; align-items: center; gap: 6px;
                font-size: 11.5px; color: var(--text-secondary); }
  .legend .glyph { font-size: 9px; line-height: 1; }
  .repolist { display: flex; flex-direction: column; gap: 14px; }
  .repoblock { display: flex; flex-direction: column; gap: 2px; }
  .rhead { display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 8px;
           padding-bottom: 4px; margin-bottom: 5px; border-bottom: 1px solid var(--gridline); }
  .rhead .rn { font-size: 12.5px; font-weight: 550; }
  .rhead .org { font-size: 10.5px; }
  .rhead .rt { font-size: 12px; font-variant-numeric: tabular-nums; color: var(--text-secondary); }
  .srow { display: grid; grid-template-columns: 13px 58px 1fr 34px; gap: 8px;
          align-items: center; height: 18px; }
  .srow .sg { font-size: 9px; line-height: 1; text-align: center; }
  .srow .sl { font-size: 11px; color: var(--text-secondary); }
  .srow .sv { font-size: 11.5px; font-variant-numeric: tabular-nums;
              text-align: right; color: var(--text-primary); }
  .srow:hover .track { background: var(--gridline); }
  @media (max-width: 520px) { .srow { grid-template-columns: 13px 44px 1fr 30px; } }

  section.tablewrap { padding: 15px 16px 8px; }
  section.tablewrap h2 { font-size: 13px; font-weight: 600; margin: 0 0 3px; }
  .thint { font-size: 11px; color: var(--text-muted); margin: 0 0 10px; }
  .scroll { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { text-align: right; padding: 7px 8px; border-bottom: 1px solid var(--gridline); white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { font-size: 11px; font-weight: 550; color: var(--text-secondary); cursor: pointer;
       user-select: none; border-bottom: 1px solid var(--baseline); }
  th:hover { color: var(--text-primary); }
  th .arrow { color: var(--text-muted); font-size: 9px; }
  td.num { font-variant-numeric: tabular-nums; }
  td.zero { color: var(--text-muted); }
  tbody tr:hover { background: var(--track); }
  .swatch { display: inline-block; width: 8px; height: 8px; border-radius: 2px; vertical-align: middle;
            margin-right: 5px; }
  .org { color: var(--text-muted); }
  a.rl { color: var(--text-primary); text-decoration: none; border-bottom: 1px solid var(--border); }
  a.rl:hover { border-bottom-color: var(--baseline); }
  a.jira { color: var(--text-secondary); text-decoration: none; font-size: 11.5px;
           border-bottom: 1px solid var(--border); }
  a.jira:hover { border-bottom-color: var(--baseline); }
  tfoot td { font-weight: 600; border-bottom: none; border-top: 1px solid var(--baseline); }

  #tip { position: fixed; pointer-events: none; opacity: 0; transition: opacity 0.08s;
         background: var(--surface-1); border: 1px solid var(--baseline); border-radius: 8px;
         padding: 8px 10px; font-size: 11.5px; color: var(--text-primary); z-index: 50;
         box-shadow: 0 4px 14px rgba(0,0,0,0.13); max-width: 260px; }
  #tip .tt { font-weight: 600; margin-bottom: 4px; word-break: break-all; }
  #tip .tr { display: flex; justify-content: space-between; gap: 14px; color: var(--text-secondary); }
  #tip .tr b { color: var(--text-primary); font-variant-numeric: tabular-nums; font-weight: 550;
               text-align: right; }

  #manual { display: none; margin-bottom: 22px; padding: 14px 16px; }
  #manual.show { display: block; }
  #manual h2 { font-size: 13px; margin: 0 0 6px; font-weight: 600; }
  #manual p { font-size: 12px; color: var(--text-secondary); margin: 0 0 9px; line-height: 1.5; }
  code.cmd { display: block; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
             font-size: 11.5px; background: var(--track); border: 1px solid var(--border);
             border-radius: 7px; padding: 9px 11px; color: var(--text-primary);
             overflow-x: auto; white-space: pre; margin-bottom: 9px; }

  footer.notes { margin-top: 20px; font-size: 11.5px; color: var(--text-muted); line-height: 1.65; }
  footer.notes p { margin: 0 0 7px; }
  footer.notes b { color: var(--text-secondary); font-weight: 550; }
  footer.notes code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; }
</style>
</head>
<body>
<div class="viz-root">
<div class="wrap">

  <header class="top">
    <div class="titles">
      <h1>Open vulnerabilities by repo</h1>
      <p class="sub">Dependabot alerts, open only, across the <span id="nrepos"></span> repos tracked under
        <a href="https://clearme.atlassian.net/browse/SP-4068" target="_blank" rel="noopener">SP-4068 Application Security Hardening</a>.</p>
    </div>
    <div class="controls">
      <span class="stamp" id="stamp"></span>
      <button id="refresh" class="primary"><span class="spin"></span><span id="rlabel">Refresh</span></button>
      <button id="theme" title="Toggle light/dark">Theme</button>
    </div>
  </header>

  <div class="card" id="manual">
    <h2>Live fetch is blocked here</h2>
    <p id="manualmsg">Frames run sandboxed, so this page cannot call the GitHub API.</p>
    <code class="cmd" id="cmdtext">cd ~/Documents/sp4068-vuln-frame &amp;&amp; FRAME_PAT=$(cat ~/.frame-token) ./refresh.sh</code>
    <div class="controls">
      <button id="copycmd">Copy command</button>
      <button id="reload">Reload page</button>
    </div>
  </div>

  <div class="sevbar">
    <span class="blabel">Severities</span>
    <div class="chips" id="sevchips"></div>
    <span class="sevnote" id="sevnote"></span>
  </div>

  <div class="tiles" id="tiles"></div>
  <div class="grid" id="panels"></div>

  <section class="card tablewrap">
    <h2>All repos</h2>
    <p class="thint">Every tracked repo and severity count. Click a column to sort; repo names link to their Dependabot alert list.</p>
    <div class="scroll">
      <table>
        <thead><tr id="thead"></tr></thead>
        <tbody id="tbody"></tbody>
        <tfoot id="tfoot"></tfoot>
      </table>
    </div>
  </section>

  <footer class="notes" id="notes"></footer>
</div>
</div>

<div id="tip" role="tooltip"></div>

<script>
var DATA = __PAYLOAD__;

var SEV = [
  { key: "critical", label: "Critical", short: "Crit", glyph: "◆", css: "var(--sev-critical)" },
  { key: "high",     label: "High",     short: "High", glyph: "▲", css: "var(--sev-high)" },
  { key: "medium",   label: "Medium",   short: "Med",  glyph: "■", css: "var(--sev-medium)" },
  { key: "low",      label: "Low",      short: "Low",  glyph: "●", css: "var(--sev-low)" }
];
var storeKey = "sp4068-gh-pat";
var sevKey = "sp4068-sev-hidden";

/* Which severities count toward every figure on the page. Hiding one removes its
   tile, panel and column and subtracts it from all totals. Persisted per browser. */
var ACTIVE = (function () {
  var on = { critical: true, high: true, medium: true, low: true };
  try {
    var raw = localStorage.getItem(sevKey);
    if (raw) JSON.parse(raw).forEach(function (k) { if (k in on) on[k] = false; });
  } catch (e) {}
  return on;
})();

function persistSev() {
  var hidden = SEV.filter(function (s) { return !ACTIVE[s.key]; })
                  .map(function (s) { return s.key; });
  try { localStorage.setItem(sevKey, JSON.stringify(hidden)); } catch (e) {}
}
function activeSev() { return SEV.filter(function (s) { return ACTIVE[s.key]; }); }
function hiddenSev() { return SEV.filter(function (s) { return !ACTIVE[s.key]; }); }
function repoTotal(r) {
  return activeSev().reduce(function (a, s) { return a + (r[s.key] || 0); }, 0);
}
function grandTotal() {
  return activeSev().reduce(function (a, s) { return a + sum(s.key); }, 0);
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}
function sum(key) {
  return DATA.repos.reduce(function (a, r) { return a + (r[key] || 0); }, 0);
}
function shortName(full) { return full.split("/")[1] || full; }
function orgOf(full) { return full.split("/")[0]; }
function alertsUrl(full) {
  return "https://github.com/" + full + "/security/dependabot?q=is%3Aopen";
}
function fmtStamp(iso) {
  var d = new Date(iso);
  if (isNaN(d)) return iso;
  return d.toLocaleString([], { year: "numeric", month: "short", day: "numeric",
                                hour: "2-digit", minute: "2-digit" });
}
function daysSince(iso) {
  if (!iso) return null;
  return Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
}

function renderSevBar() {
  document.getElementById("sevchips").innerHTML = SEV.map(function (s) {
    return '<button class="chip" type="button" data-sev="' + s.key + '"'
      + ' aria-pressed="' + (ACTIVE[s.key] ? "true" : "false") + '"'
      + ' title="' + (ACTIVE[s.key] ? 'Hide ' : 'Show ') + s.label.toLowerCase() + '">'
      + '<span class="glyph" style="color:' + s.css + '">' + s.glyph + '</span>'
      + '<span class="lbl">' + s.label + '</span>'
      + '<span class="n">' + sum(s.key).toLocaleString() + '</span>'
      + '</button>';
  }).join("");

  var hid = hiddenSev();
  var excluded = hid.reduce(function (a, s) { return a + sum(s.key); }, 0);
  document.getElementById("sevnote").textContent = hid.length
    ? "Hiding " + hid.map(function (s) { return s.label.toLowerCase(); }).join(" + ")
      + " — " + excluded.toLocaleString() + " alert" + (excluded === 1 ? "" : "s")
      + " excluded from every total below."
    : "";

  Array.prototype.forEach.call(document.querySelectorAll("#sevchips .chip"), function (b) {
    b.onclick = function () {
      var k = b.getAttribute("data-sev");
      ACTIVE[k] = !ACTIVE[k];
      persistSev();
      renderAll();
    };
  });
}

function renderTiles() {
  var act = activeSev();
  var total = grandTotal();
  var clean = DATA.repos.filter(function (r) { return repoTotal(r) === 0; }).length;
  var label = act.length === SEV.length
    ? 'Open alerts, all severities'
    : act.length
      ? 'Open alerts, ' + act.map(function (s) { return s.label.toLowerCase(); }).join(" + ")
      : 'Open alerts, no severities shown';
  var tiles = document.getElementById("tiles");
  tiles.style.setProperty("--ntiles", act.length);
  var html = '<div class="card tile hero">'
    + '<div class="label">' + label + '</div>'
    + '<div class="value">' + total.toLocaleString() + '</div>'
    + '<div class="foot">' + DATA.repos.length + ' repos · ' + clean + ' with none</div>'
    + '</div>';
  act.forEach(function (s) {
    var n = sum(s.key);
    var affected = DATA.repos.filter(function (r) { return (r[s.key] || 0) > 0; }).length;
    html += '<div class="card tile">'
      + '<div class="label"><span class="glyph" style="color:' + s.css + '">' + s.glyph + '</span>'
      + s.label + '</div>'
      + '<div class="value">' + n.toLocaleString() + '</div>'
      + '<div class="foot">' + (n
          ? affected + ' repo' + (affected === 1 ? '' : 's') + ' affected'
          : 'none open')
      + '</div></div>';
  });
  document.getElementById("tiles").innerHTML = html;
}

function renderRepoChart() {
  var act = activeSev();
  var host = document.getElementById("panels");
  if (!act.length) {
    host.innerHTML = '<section class="card panel"><p class="empty">Every severity is hidden. '
      + 'Turn one back on above to see repo breakdowns.</p></section>';
    return;
  }
  var repos = DATA.repos.filter(function (r) { return repoTotal(r) > 0; })
                        .sort(function (a, b) { return repoTotal(b) - repoTotal(a); });
  if (!repos.length) {
    host.innerHTML = '<section class="card panel"><p class="empty">No open alerts at the '
      + 'selected severities.</p></section>';
    return;
  }

  /* One scale for every repo, so bar lengths are comparable down the whole column.
     The scale max is a single severity count, never a repo or page total — say which. */
  var max = 0, maxAt = "";
  repos.forEach(function (r) {
    act.forEach(function (s) {
      if ((r[s.key] || 0) > max) {
        max = r[s.key] || 0;
        maxAt = shortName(r.repo) + " " + s.label.toLowerCase();
      }
    });
  });

  var legend = '<div class="legend">' + act.map(function (s) {
    return '<span class="li"><span class="glyph" style="color:' + s.css + '">' + s.glyph
      + '</span>' + s.label + '</span>';
  }).join("") + '</div>';

  var blocks = repos.map(function (r) {
    var bars = act.filter(function (s) { return (r[s.key] || 0) > 0; }).map(function (s) {
      var v = r[s.key] || 0;
      var pct = max ? (v / max) * 100 : 0;
      return '<div class="srow row" data-repo="' + esc(r.repo) + '" data-sev="' + s.key + '">'
        + '<span class="sg" style="color:' + s.css + '">' + s.glyph + '</span>'
        + '<span class="sl">' + s.label + '</span>'
        + '<div class="track"><div class="bar" style="width:' + pct.toFixed(2)
        + '%;background:' + s.css + '"></div></div>'
        + '<span class="sv">' + v + '</span></div>';
    }).join("");
    return '<div class="repoblock">'
      + '<div class="rhead"><span>'
      + '<a class="rl rn" href="' + alertsUrl(r.repo) + '" target="_blank" rel="noopener">'
      + esc(shortName(r.repo)) + '</a> <span class="org">' + esc(orgOf(r.repo)) + '</span>'
      + '</span><span class="rt">' + repoTotal(r) + '</span></div>'
      + bars + '</div>';
  }).join("");

  host.innerHTML = '<section class="card repochart">'
    + '<h2>Severity counts by repo</h2>'
    + '<p class="phint">All ' + repos.length + ' repo' + (repos.length === 1 ? '' : 's')
    + ' with at least one open alert at the selected severities, every severity shown. '
    + 'A severity with none is omitted.</p>'
    + '<p class="phint scalenote">Every bar uses the same scale: a full-width bar is <b>'
    + max + ' alerts</b> — the largest single severity count on the page ('
    + esc(maxAt) + '). Not a repo total, and not the ' + grandTotal().toLocaleString()
    + '-alert page total.</p>'
    + legend
    + '<div class="repolist">' + blocks + '</div>'
    + '</section>';
}

var sortKey = "critical", sortDir = -1;

function cols() {
  return [{ key: "repo", label: "Repo" }, { key: "jira", label: "Jira" }]
    .concat(activeSev().map(function (s) { return { key: s.key, label: s.short }; }))
    .concat([{ key: "total", label: "Total" }, { key: "oldest", label: "Oldest" }]);
}

function renderTable() {
  var act = activeSev();
  /* A hidden column cannot stay the sort key, or the arrow points at nothing. */
  if (!ACTIVE[sortKey] && sortKey !== "repo" && sortKey !== "jira"
      && sortKey !== "total" && sortKey !== "oldest") {
    sortKey = act.length ? act[0].key : "total";
    sortDir = -1;
  }
  var COLS = cols();
  document.getElementById("thead").innerHTML = COLS.map(function (c) {
    var sw = "";
    var s = SEV.filter(function (x) { return x.key === c.key; })[0];
    if (s) sw = '<span class="swatch" style="background:' + s.css + '"></span>';
    var arrow = sortKey === c.key
      ? ' <span class="arrow">' + (sortDir < 0 ? "▼" : "▲") + '</span>' : "";
    return '<th data-key="' + c.key + '">' + sw + c.label + arrow + '</th>';
  }).join("");

  var rows = DATA.repos.slice().sort(function (a, b) {
    var av, bv;
    if (sortKey === "repo" || sortKey === "jira") {
      av = sortKey === "repo" ? shortName(a.repo) : (a.jira || "");
      bv = sortKey === "repo" ? shortName(b.repo) : (b.jira || "");
      return av < bv ? -sortDir : av > bv ? sortDir : 0;
    }
    if (sortKey === "oldest") {
      av = daysSince(a.oldest); bv = daysSince(b.oldest);
      av = av === null ? -1 : av; bv = bv === null ? -1 : bv;
    } else if (sortKey === "total") {
      av = repoTotal(a); bv = repoTotal(b);
    } else { av = a[sortKey] || 0; bv = b[sortKey] || 0; }
    if (av === bv) {
      return act.reduce(function (acc, s) {
        return acc || ((b[s.key] || 0) - (a[s.key] || 0));
      }, 0);
    }
    return sortDir < 0 ? bv - av : av - bv;
  });

  document.getElementById("tbody").innerHTML = rows.map(function (r) {
    var jira = (r.jira || "").split(",").filter(Boolean).map(function (k) {
      return '<a class="jira" href="https://clearme.atlassian.net/browse/' + esc(k.trim())
        + '" target="_blank" rel="noopener">' + esc(k.trim()) + '</a>';
    }).join(" ");
    var d = daysSince(r.oldest);
    var cells = act.map(function (s) {
      var v = r[s.key] || 0;
      return '<td class="num' + (v ? "" : " zero") + '">' + v + '</td>';
    }).join("");
    return '<tr><td><a class="rl" href="' + alertsUrl(r.repo) + '" target="_blank" rel="noopener">'
      + esc(shortName(r.repo)) + '</a> <span class="org">' + esc(orgOf(r.repo)) + '</span></td>'
      + '<td>' + (jira || '<span class="org">—</span>') + '</td>'
      + cells
      + '<td class="num">' + repoTotal(r) + '</td>'
      + '<td class="num' + (d === null ? " zero" : "") + '">'
      + (d === null ? "—" : d + "d") + '</td></tr>';
  }).join("");

  document.getElementById("tfoot").innerHTML = '<tr><td>Total</td><td></td>'
    + act.map(function (s) { return '<td class="num">' + sum(s.key) + '</td>'; }).join("")
    + '<td class="num">' + grandTotal() + '</td><td></td></tr>';

  Array.prototype.forEach.call(document.querySelectorAll("#thead th"), function (th) {
    th.onclick = function () {
      var k = th.getAttribute("data-key");
      if (sortKey === k) sortDir = -sortDir;
      else { sortKey = k; sortDir = (k === "repo" || k === "jira") ? 1 : -1; }
      renderTable();
    };
  });
}

function renderMeta() {
  document.getElementById("stamp").textContent = "as of " + fmtStamp(DATA.fetchedAt);
  document.getElementById("nrepos").textContent = DATA.repos.length;
  var errs = DATA.repos.filter(function (r) { return r.error; });
  var notes = [
    '<b>Source:</b> GitHub Dependabot alerts, open only, severity as reported by the advisory. '
      + 'Counts are alerts, not distinct packages — one vulnerable dependency can raise several.',
    '<b>Scope:</b> the ' + DATA.repos.length + ' repos named across SP-4068’s child tickets, spanning '
      + 'the <code>secureidentity</code> and <code>unrestrictedidentity</code> orgs.',
    '<b>Name resolution:</b> <code>myclearme-bff</code> is now <code>myclearme</code>. '
      + '<code>mobile-proxy</code> is read from <code>unrestrictedidentity</code> — the '
      + '<code>secureidentity</code> copy is archived and GitHub serves no alerts for archived repos. '
      + '<code>hawaiian-service</code> (SP-4256) exists in neither org; <code>airport-hawaiian-service</code> covers it.',
    '<b>Grouped, not stacked:</b> each repo gets one labelled bar per severity, in the same '
      + 'fixed order, never a single divided bar. Red, orange and yellow are hue neighbours '
      + 'and do not clear colorblind separation floors as adjacent fills, so severity is '
      + 'carried by its glyph, its name and its number as well as its colour — never colour '
      + 'alone. Bars share one scale, and every value is also in the table.'
  ];
  var hid = hiddenSev();
  if (hid.length) notes.unshift('<b>Filtered view:</b> '
    + hid.map(function (s) { return s.label.toLowerCase(); }).join(" + ")
    + ' hidden, so every figure above excludes '
    + hid.reduce(function (a, s) { return a + sum(s.key); }, 0).toLocaleString()
    + ' alerts. The unfiltered total across all four severities is '
    + SEV.reduce(function (a, s) { return a + sum(s.key); }, 0).toLocaleString() + '.');
  if (errs.length) notes.push('<b>Unreadable:</b> ' + errs.map(function (r) {
    return esc(shortName(r.repo)) + ' (' + esc(r.error) + ')'; }).join(", ") + ' — counted as 0.');
  document.getElementById("notes").innerHTML = notes.map(function (n) { return "<p>" + n + "</p>"; }).join("");
}

function renderAll() { renderSevBar(); renderTiles(); renderRepoChart(); renderTable(); renderMeta(); }

/* tooltip */
var tip = document.getElementById("tip");
document.addEventListener("mousemove", function (e) {
  var row = e.target.closest ? e.target.closest(".row") : null;
  if (!row) { tip.style.opacity = 0; return; }
  var full = row.getAttribute("data-repo"), sev = row.getAttribute("data-sev");
  var r = DATA.repos.filter(function (x) { return x.repo === full; })[0];
  if (!r) { tip.style.opacity = 0; return; }
  var d = daysSince(r.oldest);
  tip.innerHTML = '<div class="tt">' + esc(full) + '</div>'
    + activeSev().map(function (s) {
        return '<div class="tr"><span>' + (s.key === sev ? "→ " : "") + s.label
          + '</span><b>' + (r[s.key] || 0) + '</b></div>'; }).join("")
    + '<div class="tr" style="margin-top:4px"><span>Total</span><b>' + repoTotal(r) + '</b></div>'
    + (d !== null ? '<div class="tr"><span>Oldest alert</span><b>' + d + 'd</b></div>' : '')
    + ((r.ecosystems && r.ecosystems.length)
        ? '<div class="tr"><span>Ecosystem</span><b>' + esc(r.ecosystems.join(", ")) + '</b></div>' : '')
    + ((r.topPackages && r.topPackages.length)
        ? '<div class="tr" style="margin-top:4px"><span>Top crit/high</span><b>'
          + esc(r.topPackages.map(function (p) { return p.name + " ×" + p.count; }).join("<br>"))
          + '</b></div>' : '');
  tip.style.opacity = 1;
  var pad = 14, w = tip.offsetWidth, h = tip.offsetHeight;
  var x = e.clientX + pad, y = e.clientY + pad;
  if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
  if (y + h > window.innerHeight - 8) y = e.clientY - h - pad;
  tip.style.left = Math.max(8, x) + "px";
  tip.style.top = Math.max(8, y) + "px";
});

/* theme */
document.getElementById("theme").onclick = function () {
  var cur = document.documentElement.getAttribute("data-theme");
  var dark = cur ? cur === "dark"
    : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.setAttribute("data-theme", dark ? "light" : "dark");
};

/* refresh: try a real GitHub fetch; a sandboxed frame blocks it, so fall back
   to the local command. */
var btn = document.getElementById("refresh"), rlabel = document.getElementById("rlabel");
var manual = document.getElementById("manual"), root = document.querySelector(".viz-root");

function showManual(msg) {
  manual.classList.add("show");
  if (msg) document.getElementById("manualmsg").textContent = msg;
  manual.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/* A sandboxed frame throws SecurityError on localStorage, so every access is guarded
   and falls back to a value held for this page view only. */
var credCache = null;
function readCred() {
  if (credCache) return credCache;
  try { return localStorage.getItem(storeKey); } catch (e) { return null; }
}
function writeCred(v) {
  credCache = v;
  try { localStorage.setItem(storeKey, v); } catch (e) {}
}
function clearCred() {
  credCache = null;
  try { localStorage.removeItem(storeKey); } catch (e) {}
}

function setBusy(text) {
  btn.disabled = true;
  btn.classList.add("busy");
  root.classList.add("refreshing");
  rlabel.textContent = text;
}
function clearBusy() {
  btn.disabled = false;
  btn.classList.remove("busy");
  root.classList.remove("refreshing");
  rlabel.textContent = "Refresh";
}
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

/* Probe before asking for a token: in a frame the CSP kills this, and there is no
   point prompting for a credential that can never be used. Any HTTP answer —
   including a rate-limit rejection — means the network is reachable. */
async function networkReachable() {
  try {
    await fetch("https://api.github.com/meta", { method: "GET", cache: "no-store" });
    return true;
  } catch (e) {
    return false;
  }
}

async function countsFor(full, cred) {
  var per = 100, page = 1, all = [];
  while (page <= 10) {
    var res = await fetch("https://api.github.com/repos/" + full
      + "/dependabot/alerts?state=open&per_page=" + per + "&page=" + page,
      { headers: { Authorization: "Bearer " + cred, Accept: "application/vnd.github+json" } });
    if (!res.ok) {
      var m = "HTTP " + res.status;
      try { m = (await res.json()).message || m; } catch (e) {}
      var p0 = DATA.repos.filter(function (r) { return r.repo === full; })[0] || {};
      return { repo: full, jira: p0.jira || "", error: m,
               critical: 0, high: 0, medium: 0, low: 0, total: 0 };
    }
    var batch = await res.json();
    all = all.concat(batch);
    if (batch.length < per) break;
    page++;
  }
  var c = { critical: 0, high: 0, medium: 0, low: 0 };
  all.forEach(function (a) {
    var s = a.security_advisory && a.security_advisory.severity;
    if (s && Object.prototype.hasOwnProperty.call(c, s)) c[s]++;
  });
  var byPkg = {};
  all.forEach(function (a) {
    var sv = a.security_advisory && a.security_advisory.severity;
    if (sv !== "critical" && sv !== "high") return;
    var n = a.dependency && a.dependency.package && a.dependency.package.name;
    if (n) byPkg[n] = (byPkg[n] || 0) + 1;
  });
  var prev = DATA.repos.filter(function (r) { return r.repo === full; })[0] || {};
  return {
    repo: full, jira: prev.jira || "",
    critical: c.critical, high: c.high, medium: c.medium, low: c.low, total: all.length,
    ecosystems: Object.keys(all.reduce(function (o, a) {
      var e = a.dependency && a.dependency.package && a.dependency.package.ecosystem;
      if (e) o[e] = 1; return o; }, {})).sort(),
    oldest: all.map(function (a) { return a.created_at; }).sort()[0] || null,
    topPackages: Object.keys(byPkg).map(function (n) { return { name: n, count: byPkg[n] }; })
      .sort(function (a, b) { return b.count - a.count; }).slice(0, 3)
  };
}

btn.onclick = async function () {
  var startedAt = Date.now();
  setBusy("Updating…");
  try {
    if (!(await networkReachable())) {
      showManual("This page cannot reach the GitHub API. Frames are served sandboxed "
        + "with no network access, so refresh has to run locally — the command below "
        + "re-fetches every repo and replaces this frame's content in place.");
      return;
    }

    var cred = readCred();
    if (!cred) {
      rlabel.textContent = "Waiting for token…";
      cred = window.prompt("GitHub token with read access to Dependabot alerts "
        + "(security_events or repo scope). Kept in this browser only.");
      if (!cred || !cred.trim()) return;
      cred = cred.trim();
      writeCred(cred);
    }

    var total = DATA.targets.length, results = [];
    setBusy("Updating 0/" + total);
    for (var i = 0; i < total; i += 5) {
      var chunk = DATA.targets.slice(i, i + 5);
      results = results.concat(await Promise.all(chunk.map(function (t) {
        return countsFor(t, cred); })));
      rlabel.textContent = "Updating " + results.length + "/" + total;
    }

    var authFailed = results.every(function (r) {
      return r.error && /Bad credentials|Requires authentication|401/i.test(r.error); });
    if (authFailed) {
      clearCred();
      showManual("GitHub rejected the token (" + results[0].error
        + "). It has been cleared — click Refresh to enter another.");
      return;
    }

    DATA.repos = results.sort(function (a, b) {
      return (b.critical * 1000 + b.high * 100 + b.medium * 10 + b.low)
           - (a.critical * 1000 + a.high * 100 + a.medium * 10 + a.low); });
    DATA.fetchedAt = new Date().toISOString();
    rlabel.textContent = "Rendering…";
    renderAll();
    manual.classList.remove("show");
  } catch (err) {
    showManual("Refresh failed: " + String((err && err.message) || err)
      + ". Run it locally with the command below, then reload.");
  } finally {
    /* Hold the busy state briefly so a fast failure still reads as "it tried". */
    var elapsed = Date.now() - startedAt;
    if (elapsed < 450) await sleep(450 - elapsed);
    clearBusy();
  }
};

document.getElementById("reload").onclick = function () { location.reload(); };
document.getElementById("copycmd").onclick = function (e) {
  var target = e.currentTarget;
  var text = document.getElementById("cmdtext").textContent;
  function done() {
    target.textContent = "Copied";
    setTimeout(function () { target.textContent = "Copy command"; }, 1600);
  }
  function fallbackCopy() {
    var ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); done(); }
    catch (err) { target.textContent = "Copy failed — select it"; }
    document.body.removeChild(ta);
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done, fallbackCopy);
  } else fallbackCopy();
};

renderAll();
</script>
</body>
</html>
"""

out.write_text(HTML.replace("__PAYLOAD__", payload))
print("wrote %s (%.1f KB)" % (out, out.stat().st_size / 1024))
