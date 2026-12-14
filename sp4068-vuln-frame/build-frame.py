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

wbr = [l.strip() for l in (DIR / "wbr.txt").read_text().splitlines()
       if l.strip() and not l.lstrip().startswith("#")]
untracked = [r for r in wbr if r not in targets]
if untracked:
    sys.exit("wbr.txt names repos missing from repos.txt: " + ", ".join(untracked))

payload = json.dumps({"fetchedAt": data["fetchedAt"],
                      "sla": data.get("sla"),
                      "slaSummary": data.get("slaSummary"),
                      "repos": data["repos"], "targets": targets, "wbr": wbr},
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
  h1 a { color: inherit; text-decoration: none; border-bottom: 1px solid var(--border); }
  h1 a:hover { border-bottom-color: var(--baseline); }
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
  .chip.scope { margin-left: 8px; }
  .chip.scope[aria-pressed="false"] { color: var(--text-primary); border-style: solid; }
  .chip.scope[aria-pressed="false"] .lbl { text-decoration: none; }
  .chip.scope[aria-pressed="true"] { border-color: var(--text-primary); font-weight: 600; }
  .sevnote { font-size: 12px; color: var(--text-muted); }

  .tiles { display: grid; gap: 12px; margin-bottom: 22px;
           grid-template-columns: 1.35fr repeat(var(--ntiles, 4), minmax(0, 1fr)); }
  @media (max-width: 900px) { .tiles { grid-template-columns: 1fr 1fr; } }
  .tile { padding: 15px 16px 14px; }
  .tile .label { font-size: 12px; color: var(--text-secondary); display: flex; align-items: center; gap: 7px; }
  .tile .glyph { font-size: 10px; line-height: 1; }
  .tile .value { font-size: 30px; font-weight: 600; letter-spacing: -0.02em; margin-top: 7px; line-height: 1; }
  .tile .foot { font-size: 11px; color: var(--text-muted); margin-top: 6px; }
  .tile.hero .value { font-size: 50px; letter-spacing: -0.03em; }

  .grid { display: grid; grid-template-columns: 1fr; gap: 12px; margin-bottom: 22px; }
  .panel { padding: 15px 16px 12px; }
  .panel h2 { font-size: 13px; font-weight: 600; margin: 0 0 11px; display: flex;
              align-items: baseline; gap: 9px; flex-wrap: wrap; }
  .panel h2 .hn { font-size: 11px; font-weight: 400; color: var(--text-muted); }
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

  .queue { padding: 15px 16px 13px; margin-bottom: 20px; }
  .queue h2 { font-size: 13px; font-weight: 600; margin: 0 0 12px;
              display: flex; align-items: baseline; gap: 9px; flex-wrap: wrap; }
  .queue h2 .hn { font-size: 11px; font-weight: 400; color: var(--text-muted); }
  .qgrid { min-width: 980px; }
  .qhead, .qrow { display: grid; gap: 8px; align-items: center;
                  grid-template-columns: 246px minmax(100px, 1fr) 56px
                                         repeat(var(--ncols, 6), 56px) 58px; }
  .qhead { font-size: 10.5px; font-weight: 550; color: var(--text-secondary);
           padding-bottom: 6px; border-bottom: 1px solid var(--baseline); }
  .qhead .qh { text-align: right; display: inline-flex; align-items: center;
               justify-content: flex-end; gap: 5px; }
  .qhead .qh .glyph { font-size: 9px; line-height: 1; }
  .qrow { padding: 5px 0; border-bottom: 1px solid var(--gridline); }
  .qrow:hover { background: var(--track); }
  .qrow:hover .track { background: var(--gridline); }
  .qname { font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .qname .qjira { font-size: 10.5px; margin-left: 5px; }
  /* Segmented out-of-SLA bar. The 2px surface gaps stop critical red, high orange and
     medium yellow reading as one continuous fill. */
  .segs { display: flex; gap: 2px; height: 10px; }
  .seg { min-width: 3px; }
  .seg:first-child { border-radius: 2px 0 0 2px; }
  .seg:last-child { border-radius: 0 4px 4px 0; }
  .seg:only-child { border-radius: 2px 4px 4px 2px; }
  .qoos { font-size: 12px; font-variant-numeric: tabular-nums; text-align: right;
          font-weight: 600; color: var(--text-primary); }
  .qoos.none { color: var(--text-muted); font-weight: 400; }
  .qcell { text-align: right; font-size: 11.5px; font-variant-numeric: tabular-nums;
           color: var(--text-muted); }
  .qcell b { color: var(--text-secondary); font-weight: 400; }
  .qcell.qtot b, .qcell.qtot { color: var(--text-primary); }
  .qflag { font-size: 10px; color: var(--text-muted); font-style: italic; }
  .qfoot { border-bottom: none; padding-top: 7px; }
  .qfoot .qname, .qfoot .qcell b, .qfoot .qcell { color: var(--text-primary); font-weight: 550; }

  .scroll { overflow-x: auto; }
  .org { color: var(--text-muted); }
  a.rl { color: var(--text-primary); text-decoration: none; border-bottom: 1px solid var(--border); }
  a.rl:hover { border-bottom-color: var(--baseline); }
  a.jira { color: var(--text-secondary); text-decoration: none; font-size: 11.5px;
           border-bottom: 1px solid var(--border); }
  a.jira:hover { border-bottom-color: var(--baseline); }

  .sources { display: grid; gap: 12px; grid-template-columns: repeat(3, minmax(0, 1fr));
             margin-bottom: 20px; }
  @media (max-width: 780px) { .sources { grid-template-columns: 1fr; } }
  .src { padding: 14px 16px 13px; }
  .src .label { font-size: 12px; color: var(--text-secondary); display: flex;
                align-items: baseline; gap: 7px; }
  .src .value { font-size: 30px; font-weight: 600; letter-spacing: -0.02em;
                margin-top: 6px; line-height: 1; font-variant-numeric: tabular-nums; }
  .src .foot { font-size: 11px; color: var(--text-muted); margin-top: 6px; line-height: 1.5; }
  .src.dim .value { color: var(--text-muted); }

  .secheading { font-size: 10.5px; font-weight: 600; letter-spacing: 0.07em;
                text-transform: uppercase; color: var(--text-muted);
                margin: 0 0 9px; display: flex; align-items: baseline; gap: 8px; }

  .pill { display: inline-flex; align-items: center; gap: 5px; font-size: 10.5px;
          font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em;
          padding: 2px 8px; border-radius: 999px; border: 1px solid currentColor; }
  .pill.green  { color: #2f8f4e; }
  .pill.yellow { color: var(--sev-medium); }
  .pill.red    { color: var(--sev-critical); }
  .tile.hero .pill { margin-top: 8px; }
  /* Two-tone SLA bar: within-SLA portion then the breached remainder. */
  .bar.within   { border-radius: 0; opacity: 0.45; }
  .bar.breached { border-radius: 0 4px 4px 0; position: absolute; top: 0; }
  .slarow { display: grid; grid-template-columns: 84px 1fr 96px; align-items: center;
            gap: 10px; padding: 3px 0; font-size: 12px; }
  @media (max-width: 520px) { .slarow { grid-template-columns: 62px 1fr 78px; } }
  .slarow .rt { text-align: right; color: var(--text-secondary);
                font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; }
  .unconf { font-size: 10px; color: var(--text-muted); font-style: italic; }

  .rulechips { display: flex; gap: 5px; flex-wrap: wrap; margin: 5px 0 0; }
  .badge { display: inline-flex; align-items: center; gap: 5px; font-size: 10.5px;
           padding: 2px 7px; border-radius: 999px; background: var(--track);
           border: 1px solid var(--border); color: var(--text-secondary);
           font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .badge .bg { font-size: 8px; line-height: 1; }
  .badge .bn { font-variant-numeric: tabular-nums; color: var(--text-primary); font-weight: 550; }

  .typerow { display: grid; grid-template-columns: 13px 1fr auto auto; gap: 9px;
             align-items: center; min-height: 22px; }
  .typerow .tg { font-size: 9px; line-height: 1; text-align: center; }
  .typerow .tn { font-size: 11.5px; color: var(--text-primary); overflow: hidden;
                 text-overflow: ellipsis; white-space: nowrap; }
  .typerow .tv { font-size: 10.5px; color: var(--text-muted); }
  .typerow .tc { font-size: 11.5px; font-variant-numeric: tabular-nums;
                 text-align: right; color: var(--text-primary); min-width: 20px; }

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

</style>
</head>
<body>
<div class="viz-root">
<div class="wrap">

  <header class="top">
    <div class="titles">
      <h1><a href="https://clearme.atlassian.net/browse/SP-4068" target="_blank" rel="noopener">SP-4068</a>
        open security alerts, <span id="nrepos"></span> repos</h1>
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
    <p>First time: <code>git clone https://github.com/simeonthomas238/simeon-ai-automations.git ~/simeon-ai-automations</code>, and save your frame token to <code>~/.frame-token</code>.</p>
    <code class="cmd" id="cmdtext">cd ~/simeon-ai-automations/sp4068-vuln-frame &amp;&amp; FRAME_PAT=$(cat ~/.frame-token) ./refresh.sh</code>
    <div class="controls">
      <button id="copycmd">Copy command</button>
      <button id="reload">Reload page</button>
    </div>
  </div>

  <h2 class="secheading">Remediation SLA</h2>
  <div class="tiles" id="slatiles"></div>
  <div class="grid" id="slapanels"></div>

  <h2 class="secheading">Alert sources</h2>
  <div class="sources" id="sources"></div>

  <div class="sevbar">
    <span class="blabel">Severities</span>
    <div class="chips" id="sevchips"></div>
    <span class="sevnote" id="sevnote"></span>
  </div>

  <div id="queue"></div>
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

/* WBR narrows every figure to the repos on the WBR list. DATA.repos is swapped rather
   than filtered per render, so each total, tile and panel follows without its own check. */
var scopeKey = "sp4068-scope";
var WBR = DATA.wbr || [];
var ALL_REPOS = DATA.repos;
var ALL_SUMMARY = DATA.slaSummary;
var SCOPE = (function () {
  try { return localStorage.getItem(scopeKey) === "wbr" ? "wbr" : "all"; }
  catch (e) { return "all"; }
})();

function applyScope() {
  if (SCOPE === "wbr") {
    DATA.repos = ALL_REPOS.filter(function (r) { return WBR.indexOf(r.repo) >= 0; });
    recomputeSlaSummary();
  } else {
    DATA.repos = ALL_REPOS;
    DATA.slaSummary = ALL_SUMMARY;
  }
}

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

function securityUrl(full) { return "https://github.com/" + full + "/security"; }

var CODE_EMPTY = { state: "unavailable", note: "", critical: 0, high: 0, medium: 0, low: 0,
                   quality: 0, total: 0, tools: [], oldest: null, topRules: [] };
var SEC_EMPTY = { state: "unavailable", note: "", total: 0, active: 0, inactive: 0,
                  unknown: 0, bypassed: 0, oldest: null, types: [] };
function codeOf(r) { return r.code || CODE_EMPTY; }
function secretsOf(r) { return r.secrets || SEC_EMPTY; }

/* Code scanning shares Dependabot's four severity buckets, so the chips filter it too.
   Alerts CodeQL reports with no security severity are quality findings — they are held
   out of every severity figure and reported on their own. */
function codeTotal(r) {
  var c = codeOf(r);
  return activeSev().reduce(function (a, s) { return a + (c[s.key] || 0); }, 0);
}
function codeSum(key) {
  return DATA.repos.reduce(function (a, r) { return a + (codeOf(r)[key] || 0); }, 0);
}
function codeGrand() {
  return activeSev().reduce(function (a, s) { return a + codeSum(s.key); }, 0);
}
function secretSum(key) {
  return DATA.repos.reduce(function (a, r) { return a + (secretsOf(r)[key] || 0); }, 0);
}
function countState(pick, state) {
  return DATA.repos.filter(function (r) { return pick(r).state === state; }).length;
}

/* Secret scanning has no severity of its own. GitHub's validity check is the closest
   thing to one: a live credential is the emergency, an unverifiable one is not proof
   of safety. Mapped onto the existing palette so nothing new has to be learned. */
var VALIDITY = {
  active:   { label: "live",        glyph: "◆", css: "var(--sev-critical)" },
  unknown:  { label: "unverified",  glyph: "■", css: "var(--sev-medium)" },
  inactive: { label: "revoked",     glyph: "●", css: "var(--sev-low)" }
};

function renderSources() {
  var n = DATA.repos.length;
  var cards = [
    { label: "Dependabot", value: grandTotal(),
      foot: DATA.repos.filter(function (r) { return repoTotal(r) > 0; }).length
            + " of " + n + " affected" },
    { label: "Code scanning", value: codeGrand(),
      foot: DATA.repos.filter(function (r) { return codeTotal(r) > 0; }).length
            + " of " + n + " affected · scanned on " + countState(codeOf, "ok")
            + " of " + n },
    { label: "Secret scanning", value: secretSum("total"),
      foot: DATA.repos.filter(function (r) { return secretsOf(r).total > 0; }).length
            + " of " + n + " affected · " + secretSum("active") + " live" }
  ];

  document.getElementById("sources").innerHTML = cards.map(function (c) {
    return '<div class="card src' + (c.value ? "" : " dim") + '">'
      + '<div class="label">' + c.label + '</div>'
      + '<div class="value">' + c.value.toLocaleString() + '</div>'
      + '<div class="foot">' + c.foot + '</div>'
      + '</div>';
  }).join("");
}

/* --- The work queue -------------------------------------------------------
   One row per repo, every severity plus secrets in one place. The bar is the
   out-of-SLA count on a scale shared by every row, and rows are ordered by the
   severity of what is already late, so the top of the list is the work to pick
   up first. */
var SECRET_COL = { key: "secrets", label: "Secrets", short: "Secrets", glyph: "◇",
                   css: "var(--text-muted)" };

function slaBucket(list, k) {
  return (list || []).filter(function (x) { return x.key === k; })[0] || null;
}

/* Dependabot and CodeQL share one severity scale, so a repo's Critical is both
   feeds' Criticals added, not two numbers to reconcile. */
function openFor(r, k) { return (r[k] || 0) + (codeOf(r)[k] || 0); }
/* r.sla spans all three feeds; secret alerts land in the High bucket. */
function overFor(r, k) {
  var d = slaBucket(r.sla, k);
  return d ? d.breached : 0;
}

function queueRow(r) {
  var sec = secretsOf(r);
  var cells = {}, open = 0, over = 0, dep = 0, worst = [];
  var tiers = { critical: 0, high: 0, medium: 0, low: 0 };
  SEV.forEach(function (s) {
    if (!ACTIVE[s.key]) return;
    var c = { open: openFor(r, s.key), over: overFor(r, s.key) };
    cells[s.key] = c;
    open += c.open; over += c.over; dep += r[s.key] || 0; tiers[s.key] += c.over;
    /* worstDays is the oldest alert in the bucket, so when anything in it is
       breached that age *is* the worst breach age. */
    var b = slaBucket(r.sla, s.key);
    if (b && b.breached && b.worstDays !== null && b.worstDays !== undefined) {
      worst.push(b.worstDays);
    }
  });
  cells.secrets = { open: sec.total || 0 };
  open += cells.secrets.open;
  return { r: r, cells: cells, tiers: tiers, open: open, over: over, dep: dep,
           worstDays: worst.length ? Math.max.apply(null, worst) : null };
}

/* Priority is lexicographic, not a weighted sum: one late Critical outranks forty
   late Mediums, and no number of late Lows ever promotes a repo past a Critical. */
function queueRank(q) {
  return [q.tiers.critical, q.tiers.high, q.tiers.medium, q.tiers.low,
          q.worstDays || 0, q.open];
}

function byQueueRank(a, b) {
  var ra = queueRank(a), rb = queueRank(b);
  for (var i = 0; i < ra.length; i++) { if (rb[i] !== ra[i]) return rb[i] - ra[i]; }
  return shortName(a.r.repo) < shortName(b.r.repo) ? -1 : 1;
}

function secretWhy(r) {
  var s = secretsOf(r);
  if (!s.total) return "";
  var parts = ["active", "unknown", "inactive"].filter(function (k) { return s[k]; })
    .map(function (k) { return s[k] + " " + VALIDITY[k].label; });
  if (s.bypassed) parts.push(s.bypassed + " pushed past push protection");
  return parts.join(", ");
}

/* Plain open count. The out-of-SLA numbers all live in the bar and its total, so
   repeating a late/open split in every cell was five columns saying the same thing.

   `n/s` is reserved for "GitHub never looked" — reporting that as 0 would call an
   unscanned repo a clean one, the one mistake this dashboard must not make. A feed that
   errored reads `?` instead: it may have findings, we just could not read them. */
function qcell(c, state, why) {
  var title = why ? ' title="' + esc(why) + '"' : '';
  var k = 'class="qcell"';
  if (state === "never-run") return '<span ' + k + title + '>n/s</span>';
  if (state && state !== "ok") return '<span ' + k + title + '>?</span>';
  if (!c.open) return '<span ' + k + '>—</span>';
  return '<span ' + k + title + '><b>' + c.open + '</b></span>';
}

/* Segmented bar: one fill per severity, out-of-SLA counts only, on a scale shared by
   every row. 2px surface gaps keep neighbouring hues from reading as one fill. */
function qbar(q, max) {
  var segs = SEV.filter(function (s) { return q.tiers[s.key] > 0; }).map(function (s) {
    var n = q.tiers[s.key];
    return '<div class="seg" style="flex:' + n + ' 0 auto;background:' + s.css
      + '" title="' + n + ' late at the ' + s.label.toLowerCase() + ' tier"></div>';
  }).join("");
  var pct = max ? (q.over / max) * 100 : 0;
  return '<div class="track"><div class="segs" style="width:' + pct.toFixed(2)
    + '%">' + segs + '</div></div>';
}

/* Two decompositions of the same Open total, side by side: by severity (Dependabot and
   CodeQL summed, since they share one scale) and by feed. Both add to Open, so a row
   never has to be reconciled against another view. */
var FEED_COLS = [
  { key: "code",    short: "Code" },
  { key: "secrets", short: "Secrets" }
];

function renderQueue() {
  var host = document.getElementById("queue");
  var act = activeSev();
  var ncols = act.length + FEED_COLS.length;

  var rows = DATA.repos.map(queueRow).sort(byQueueRank);
  var totOver = rows.reduce(function (n, q) { return n + q.over; }, 0);
  var totOpen = rows.reduce(function (n, q) { return n + q.open; }, 0);
  var max = rows.reduce(function (m, q) { return Math.max(m, q.over); }, 0);

  var head = '<div class="qhead">'
    + '<span>Repo</span>'
    + '<span>Out of SLA, by severity</span>'
    + '<span class="qh">Late</span>'
    + act.map(function (c) {
        return '<span class="qh"><span class="glyph" style="color:' + c.css + '">'
          + c.glyph + '</span>' + c.short + '</span>'; }).join("")
    + FEED_COLS.map(function (c) {
        return '<span class="qh">' + c.short + '</span>';
      }).join("")
    + '<span class="qh">Open</span>'
    + '</div>';

  var body = rows.map(function (q) {
    var r = q.r, c = codeOf(r), sec = secretsOf(r);
    /* Dependabot has no column of its own now, so a failed Dependabot read would
       otherwise vanish into the severity counts as zeros. */
    var depErr = r.error ? ' <span class="qflag" title="Dependabot alerts are not '
      + 'readable: ' + esc(r.error) + '">dep ?</span>' : "";
    var jira = (r.jira || "").split(",").filter(Boolean).slice(0, 1).map(function (k) {
      return '<a class="jira qjira" href="https://clearme.atlassian.net/browse/'
        + esc(k.trim()) + '" target="_blank" rel="noopener">' + esc(k.trim()) + '</a>';
    }).join("");
    return '<div class="qrow row" data-repo="' + esc(r.repo) + '">'
      + '<span class="qname"><a class="rl" href="' + securityUrl(r.repo)
      + '" target="_blank" rel="noopener">' + esc(shortName(r.repo)) + '</a>'
      + jira + depErr + '</span>'
      + qbar(q, max)
      + '<span class="qoos' + (q.over ? "" : " none") + '">' + q.over + '</span>'
      + act.map(function (sv) { return qcell(q.cells[sv.key]); }).join("")
      + qcell({ open: codeTotal(r) }, c.state,
              c.state === "never-run"
                ? "CodeQL has no completed analysis here — unknown, not clean"
                : c.state === "ok" ? "" : "Code scanning is not readable: " + (c.note || c.state))
      + qcell({ open: sec.total }, sec.state,
              sec.state === "ok" ? secretWhy(r)
                : "Secret scanning is not readable: " + (sec.note || sec.state))
      + '<span class="qcell qtot">' + q.open + '</span>'
      + '</div>';
  }).join("");

  var foot = '<div class="qrow qfoot">'
    + '<span class="qname">' + DATA.repos.length + ' repos</span><span></span>'
    + '<span class="qoos">' + totOver.toLocaleString() + '</span>'
    + act.map(function (sv) {
        return '<span class="qcell"><b>' + (sum(sv.key) + codeSum(sv.key)) + '</b></span>';
      }).join("")
    + '<span class="qcell"><b>' + codeGrand().toLocaleString() + '</b></span>'
    + '<span class="qcell"><b>' + secretSum("total") + '</b></span>'
    + '<span class="qcell qtot">' + totOpen.toLocaleString() + '</span>'
    + '</div>';

  host.innerHTML = '<section class="card queue">'
    + '<h2>' + totOver.toLocaleString() + ' of ' + totOpen.toLocaleString()
    + ' open alerts are out of SLA</h2>'
    + '<div class="scroll"><div class="qgrid" style="--ncols:' + ncols + '">'
    + head + body + foot + '</div></div>'
    + '</section>';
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
  }).join("")
    + '<button class="chip scope" type="button" data-scope="wbr"'
    + ' aria-pressed="' + (SCOPE === "wbr" ? "true" : "false") + '"'
    + ' title="' + (SCOPE === "wbr" ? "Show all repos" : "Show WBR repos only") + '">'
    + '<span class="lbl">WBR</span>'
    + '<span class="n">' + WBR.length + '</span>'
    + '</button>';

  var hid = hiddenSev();
  /* Both feeds, not just Dependabot — the chips filter CodeQL on the same scale, so
     counting only Dependabot understated what a filtered screenshot leaves out. */
  var excluded = hid.reduce(function (a, s) { return a + sum(s.key) + codeSum(s.key); }, 0);
  var notes = [];
  if (SCOPE === "wbr") {
    notes.push("WBR repos only — " + DATA.repos.length + " of " + ALL_REPOS.length + ".");
  }
  if (hid.length) {
    notes.push("Hiding " + hid.map(function (s) { return s.label.toLowerCase(); }).join(" + ")
      + " — " + excluded.toLocaleString() + " alert" + (excluded === 1 ? "" : "s")
      + " excluded from every total below.");
  }
  document.getElementById("sevnote").textContent = notes.join(" ");

  var scopeChip = document.querySelector('#sevchips .chip[data-scope]');
  scopeChip.onclick = function () {
    SCOPE = SCOPE === "wbr" ? "all" : "wbr";
    try { localStorage.setItem(scopeKey, SCOPE); } catch (e) {}
    applyScope();
    renderAll();
  };

  Array.prototype.forEach.call(document.querySelectorAll("#sevchips .chip[data-sev]"), function (b) {
    b.onclick = function () {
      var k = b.getAttribute("data-sev");
      ACTIVE[k] = !ACTIVE[k];
      persistSev();
      renderAll();
    };
  });
}

/* --- Remediation SLA ------------------------------------------------------
   Scores the "Security First" Engineering Principle: 100% of Criticals and
   Highs within SLA is Green, 90% Yellow, below that Red. Medium and Low are
   shown for context but deliberately excluded from the score — their limits
   are unconfirmed, so folding them in would move the headline number on the
   strength of a guess. */
function slaStatus(pct) {
  if (pct >= 100) return { cls: "green",  label: "On track" };
  if (pct >= 90)  return { cls: "yellow", label: "Below target" };
  return { cls: "red", label: "Off track" };
}

function sevMeta(key) {
  var m = SEV.filter(function (s) { return s.key === key; })[0];
  return m || { key: key, label: key, glyph: "•", css: "var(--sev-low)" };
}

/* SLA limits, mirrored from fetch-vulns.sh so the in-browser Refresh produces the
   same numbers as the shell rebuild. Change both together. */
var SLA = (DATA && DATA.sla) || {
  critical: 14, high: 30, medium: 90, low: 120,
  confirmed: { critical: true, high: true, medium: false, low: false }
};

function ageDays(iso) {
  var t = Date.parse(iso);
  if (isNaN(t)) return null;
  return Math.floor((Date.now() - t) / 86400000);
}

/* aged: [{sev, days, pkg, url}] -> the same per-repo shape jq emits. */
function slaRollupJs(aged) {
  return ["critical", "high", "medium", "low"].map(function (k) {
    var g = aged.filter(function (a) { return a.sev === k; });
    var lim = SLA[k];
    return {
      key: k, limit: lim, total: g.length,
      within: g.filter(function (a) { return a.days <= lim; }).length,
      breached: g.filter(function (a) { return a.days > lim; }).length,
      worstDays: g.length ? Math.max.apply(null, g.map(function (a) { return a.days; })) : null
    };
  }).filter(function (b) { return b.total > 0; });
}

function slaBreachesJs(aged) {
  return aged.filter(function (a) {
      var lim = SLA[a.sev];
      return lim !== undefined && a.days > lim; })
    .sort(function (a, b) { return b.days - a.days; })
    .slice(0, 5);
}

/* Breaches restricted to the scored severities. Kept separate rather than filtering
   slaBreachesJs's truncated top-5, which would drop a crit/high breach sitting
   behind five older mediums and rank the repo by an unscored severity. */
function slaBreachesScoredJs(aged) {
  return aged.filter(function (a) {
      if (a.sev !== "critical" && a.sev !== "high") return false;
      var lim = SLA[a.sev];
      return lim !== undefined && a.days > lim; })
    .sort(function (a, b) { return b.days - a.days; })
    .slice(0, 5);
}

/* Rebuild DATA.slaSummary from DATA.repos — used after a client-side refresh,
   mirroring the org-wide rollup in fetch-vulns.sh. */
function recomputeSlaSummary() {
  var repos = DATA.repos || [];
  var bySeverity = ["critical", "high", "medium", "low"].map(function (k) {
    var g = [];
    repos.forEach(function (r) {
      (r.sla || []).forEach(function (b) { if (b.key === k) g.push(b); });
    });
    var worst = g.map(function (b) { return b.worstDays; })
                 .filter(function (d) { return d !== null && d !== undefined; });
    return {
      key: k, limit: SLA[k], confirmed: !!(SLA.confirmed && SLA.confirmed[k]),
      total:    g.reduce(function (n, b) { return n + b.total; }, 0),
      within:   g.reduce(function (n, b) { return n + b.within; }, 0),
      breached: g.reduce(function (n, b) { return n + b.breached; }, 0),
      worstDays: worst.length ? Math.max.apply(null, worst) : null,
      repos: g.filter(function (b) { return b.breached > 0; }).length
    };
  });
  var scoredRows = bySeverity.filter(function (b) {
    return b.key === "critical" || b.key === "high"; });
  var breachedRepos = repos.map(function (r) {
    var ch = (r.sla || []).filter(function (b) {
      return b.key === "critical" || b.key === "high"; });
    var chb = r.breachesScored || [];
    var days = chb.map(function (x) { return x.days; });
    return {
      repo: r.repo, jira: r.jira,
      breached: ch.reduce(function (n, b) { return n + b.breached; }, 0),
      worstDays: days.length ? Math.max.apply(null, days) : null,
      worst: chb[0] || null
    };
  }).filter(function (r) { return r.breached > 0; })
    .sort(function (a, b) { return (b.worstDays || 0) - (a.worstDays || 0); });

  DATA.sla = SLA;
  DATA.slaSummary = {
    bySeverity: bySeverity,
    scored: {
      total:    scoredRows.reduce(function (n, b) { return n + b.total; }, 0),
      within:   scoredRows.reduce(function (n, b) { return n + b.within; }, 0),
      breached: scoredRows.reduce(function (n, b) { return n + b.breached; }, 0)
    },
    breachedRepos: breachedRepos
  };
}

function renderSla() {
  var tiles = document.getElementById("slatiles");
  var host = document.getElementById("slapanels");
  var s = DATA.slaSummary;
  if (!s || !s.scored) {
    tiles.innerHTML = "";
    host.innerHTML = '<section class="card panel"><h2>SLA data not available</h2>'
      + '<p class="empty">This dashboard was built before SLA tracking was added. '
      + 'Refresh it to populate remediation-SLA figures.</p></section>';
    return;
  }

  var sc = s.scored;
  var pct = sc.total ? (100 * sc.within / sc.total) : 100;
  var st = slaStatus(pct);
  var sevRows = s.bySeverity || [];

  tiles.style.setProperty("--ntiles", sevRows.length);
  var html = '<div class="card tile hero">'
    + '<div class="label">Criticals + Highs within SLA</div>'
    + '<div class="value">' + (sc.total ? pct.toFixed(0) + "%" : "n/a") + '</div>'
    + '<div class="foot">' + sc.within.toLocaleString() + ' of '
    + sc.total.toLocaleString() + ' · ' + sc.breached.toLocaleString() + ' breached</div>'
    + '<div><span class="pill ' + st.cls + '">' + st.label + '</span></div>'
    + '</div>';

  sevRows.forEach(function (b) {
    var m = sevMeta(b.key);
    var bp = b.total ? (100 * b.within / b.total) : 100;
    html += '<div class="card tile">'
      + '<div class="label"><span class="glyph" style="color:' + m.css + '">' + m.glyph
      + '</span>' + m.label + ' breached</div>'
      + '<div class="value">' + b.breached.toLocaleString() + '</div>'
      + '<div class="foot">limit ' + b.limit + 'd'
      + (b.confirmed ? '' : '<span class="unconf"> ?</span>')
      + ' · worst ' + (b.worstDays || 0) + 'd · '
      + bp.toFixed(0) + '% within</div></div>';
  });
  tiles.innerHTML = html;

  /* Per-severity split. Bar width is share of that severity's own total, so the
     four rows are comparable as percentages rather than as raw counts. */
  var rows = (s.bySeverity || []).map(function (b) {
    var m = sevMeta(b.key);
    var wp = b.total ? (100 * b.within / b.total) : 0;
    var bpct = b.total ? (100 * b.breached / b.total) : 0;
    return '<div class="slarow">'
      + '<span><span class="glyph" style="color:' + m.css + '">' + m.glyph + '</span> '
      + m.label + '</span>'
      + '<div class="track">'
      + '<div class="bar within" style="width:' + wp.toFixed(2) + '%;background:#2f8f4e"></div>'
      + '<div class="bar breached" style="left:' + wp.toFixed(2) + '%;width:'
      + bpct.toFixed(2) + '%;background:' + m.css + '"></div>'
      + '</div>'
      + '<span class="rt">' + b.breached + '/' + b.total + ' · ' + b.limit + 'd'
      + (b.confirmed ? '' : '<span class="unconf"> ?</span>') + '</span>'
      + '</div>';
  }).join("");

  var left = '<section class="card panel">'
    + '<h2>Within SLA by severity</h2>'
    + rows + '</section>';

  host.innerHTML = left;
}

function renderMeta() {
  document.getElementById("stamp").textContent = "as of " + fmtStamp(DATA.fetchedAt);
  document.getElementById("nrepos").textContent = DATA.repos.length;
}

function renderAll() {
  renderSla(); renderSevBar(); renderQueue(); renderSources();
  renderMeta();
}

/* tooltip */
var tip = document.getElementById("tip");
document.addEventListener("mousemove", function (e) {
  var row = e.target.closest ? e.target.closest(".row") : null;
  if (!row) { tip.style.opacity = 0; return; }
  var full = row.getAttribute("data-repo");
  var r = DATA.repos.filter(function (x) { return x.repo === full; })[0];
  if (!r) { tip.style.opacity = 0; return; }
  var d = daysSince(r.oldest);
  var q = queueRow(r);
  var sec = secretsOf(r);
  var val = ["active", "unknown", "inactive"].filter(function (k) { return sec[k]; })
    .map(function (k) { return sec[k] + " " + VALIDITY[k].label; }).join(", ");
  tip.innerHTML = '<div class="tt">' + esc(full) + '</div>'
    + activeSev().map(function (s) {
        var c = q.cells[s.key];
        return '<div class="tr"><span>' + s.label + '</span><b>' + c.over + ' late / '
          + c.open + ' open</b></div>'; }).join("")
    + '<div class="tr"><span>' + SECRET_COL.label + '</span><b>'
    + q.cells.secrets.open + ' open</b></div>'
    + '<div class="tr" style="margin-top:4px"><span>Out of SLA</span><b>'
    + q.over + ' of ' + q.open + '</b></div>'
    + (q.worstDays !== null
        ? '<div class="tr"><span>Worst breach</span><b>' + q.worstDays + 'd</b></div>' : '')
    + (d !== null ? '<div class="tr"><span>Oldest alert</span><b>' + d + 'd</b></div>' : '')
    + (val ? '<div class="tr"><span>Secrets</span><b>' + esc(val) + '</b></div>' : '')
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

async function pagedFetch(path, cred, extraQuery) {
  var per = 100, page = 1, all = [];
  while (page <= 10) {
    var res = await fetch("https://api.github.com/" + path
      + "?state=open&per_page=" + per + "&page=" + page
      + (extraQuery ? "&" + extraQuery : ""),
      { headers: { Authorization: "Bearer " + cred, Accept: "application/vnd.github+json" } });
    if (!res.ok) {
      var m = "HTTP " + res.status;
      try { m = (await res.json()).message || m; } catch (e) {}
      return { ok: false, error: m, items: [] };
    }
    var batch = await res.json();
    all = all.concat(batch);
    if (batch.length < per) break;
    page++;
  }
  return { ok: true, error: "", items: all };
}

/* Mirrors classify() in fetch-vulns.sh — same three states, same reasoning. */
function classifyState(msg, kind) {
  var m = String(msg || "").toLowerCase();
  if (m.indexOf("no analysis") >= 0) return "never-run";
  if (m.indexOf("disabled") >= 0 || m.indexOf("not enabled") >= 0
      || m.indexOf("advanced security") >= 0) return "disabled";
  if (m.indexOf("must have admin") >= 0 || m.indexOf("resource not accessible") >= 0
      || m.indexOf("forbidden") >= 0) return "no-access";
  if (m.indexOf("not found") >= 0) return kind === "code" ? "never-run" : "no-access";
  return "unavailable";
}

async function codeFor(full, cred) {
  var r = await pagedFetch("repos/" + full + "/code-scanning/alerts", cred);
  if (!r.ok) {
    var e = {}; for (var k in CODE_EMPTY) e[k] = CODE_EMPTY[k];
    e.state = classifyState(r.error, "code"); e.note = r.error;
    e.tools = []; e.topRules = [];
    return e;
  }
  var out = { state: "ok", note: "", critical: 0, high: 0, medium: 0, low: 0, quality: 0,
              total: r.items.length, tools: [], oldest: null, topRules: [] };
  var byRule = {}, tools = {};
  r.items.forEach(function (a) {
    var sv = (a.rule && a.rule.security_severity_level) || "none";
    if (sv === "none") out.quality++;
    else if (Object.prototype.hasOwnProperty.call(out, sv)) out[sv]++;
    var id = a.rule && a.rule.id;
    if (id) {
      if (!byRule[id]) byRule[id] = { id: id, sev: sv, count: 0 };
      byRule[id].count++;
    }
    if (a.tool && a.tool.name) tools[a.tool.name] = 1;
  });
  out.aged = r.items.map(function (a) {
    return { src: "code", sev: (a.rule && a.rule.security_severity_level) || null,
             days: ageDays(a.created_at), rule: (a.rule && a.rule.id) || null,
             url: a.html_url || null };
  }).filter(function (a) { return a.sev && a.days !== null; });
  out.tools = Object.keys(tools).sort();
  out.oldest = r.items.map(function (a) { return a.created_at; }).sort()[0] || null;
  out.topRules = Object.keys(byRule).map(function (k) { return byRule[k]; })
    .sort(function (a, b) { return b.count - a.count; }).slice(0, 3);
  return out;
}

/* Mirrors GENERIC_SECRET_TYPES in fetch-vulns.sh. */
var GENERIC_SECRET_TYPES = "azure_sql_connection_string,generic_private_key,http_basic_authentication_header,http_bearer_authentication_header,jdbc_connection_string,mongodb_connection_string,mysql_connection_string,openssh_private_key,password,pgp_private_key,postgres_connection_string,rsa_private_key,ssh_dsa_private_key,ssh_ec_private_key";

async function secretsFor(full, cred) {
  var r = await pagedFetch("repos/" + full + "/secret-scanning/alerts", cred);
  if (!r.ok) {
    var e = {}; for (var k in SEC_EMPTY) e[k] = SEC_EMPTY[k];
    e.state = classifyState(r.error, "secret"); e.note = r.error; e.types = [];
    return e;
  }
  var g = await pagedFetch("repos/" + full + "/secret-scanning/alerts", cred,
                           "secret_type=" + GENERIC_SECRET_TYPES);
  if (g.ok) {
    var seen = {};
    r.items = r.items.concat(g.items).filter(function (a) {
      if (seen[a.number]) return false;
      seen[a.number] = 1; return true;
    });
  }
  /* Only counts, type names and validity are lifted out — never a.secret. */
  var out = { state: "ok", note: "", total: r.items.length, active: 0, inactive: 0,
              unknown: 0, bypassed: 0, oldest: null, types: [] };
  var byType = {};
  r.items.forEach(function (a) {
    var v = a.validity || "unknown";
    if (v === "active") out.active++;
    else if (v === "inactive") out.inactive++;
    else out.unknown++;
    if (a.push_protection_bypassed === true) out.bypassed++;
    var n = a.secret_type_display_name || a.secret_type || "unknown type";
    if (!byType[n]) byType[n] = { name: n, count: 0, active: 0, inactive: 0, unknown: 0 };
    byType[n].count++;
    if (v === "active") byType[n].active++;
    else if (v === "inactive") byType[n].inactive++;
    else byType[n].unknown++;
  });
  /* Secret alerts have no severity; they are held to the High SLA. */
  out.aged = r.items.map(function (a) {
    return { src: "secret", sev: "high", days: ageDays(a.created_at),
             type: a.secret_type_display_name || a.secret_type || null,
             url: a.html_url || null };
  }).filter(function (a) { return a.days !== null; });
  out.oldest = r.items.map(function (a) { return a.created_at; }).sort()[0] || null;
  out.types = Object.keys(byType).map(function (k) { return byType[k]; })
    .sort(function (a, b) { return b.count - a.count; });
  return out;
}

async function countsFor(full, cred) {
  var dep = await pagedFetch("repos/" + full + "/dependabot/alerts", cred);
  var code = await codeFor(full, cred);
  var secrets = await secretsFor(full, cred);
  var feedAged = (code.aged || []).concat(secrets.aged || []);
  delete code.aged; delete secrets.aged;
  if (!dep.ok) {
    var p0 = DATA.repos.filter(function (r) { return r.repo === full; })[0] || {};
    return { repo: full, jira: p0.jira || "", error: dep.error,
             critical: 0, high: 0, medium: 0, low: 0, total: 0,
             sla: slaRollupJs(feedAged), breaches: slaBreachesJs(feedAged),
             breachesScored: slaBreachesScoredJs(feedAged), code: code, secrets: secrets };
  }
  var all = dep.items;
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
  var aged = all.map(function (a) {
    return {
      src: "dependabot",
      sev: (a.security_advisory && a.security_advisory.severity) || null,
      days: ageDays(a.created_at),
      pkg: (a.dependency && a.dependency.package && a.dependency.package.name) || null,
      ghsa: (a.security_advisory && a.security_advisory.ghsa_id) || null,
      url: a.html_url || null
    }; }).filter(function (a) { return a.sev && a.days !== null; }).concat(feedAged);
  return {
    repo: full, jira: prev.jira || "",
    critical: c.critical, high: c.high, medium: c.medium, low: c.low, total: all.length,
    sla: slaRollupJs(aged), breaches: slaBreachesJs(aged),
    breachesScored: slaBreachesScoredJs(aged),
    ecosystems: Object.keys(all.reduce(function (o, a) {
      var e = a.dependency && a.dependency.package && a.dependency.package.ecosystem;
      if (e) o[e] = 1; return o; }, {})).sort(),
    oldest: all.map(function (a) { return a.created_at; }).sort()[0] || null,
    topPackages: Object.keys(byPkg).map(function (n) { return { name: n, count: byPkg[n] }; })
      .sort(function (a, b) { return b.count - a.count; }).slice(0, 3),
    code: code, secrets: secrets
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
      cred = window.prompt("GitHub token with read access to Dependabot, code scanning "
        + "and secret scanning alerts (repo, or security_events + secret_scanning_alerts). "
        + "Kept in this browser only.");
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

    ALL_REPOS = DATA.repos = results.sort(function (a, b) {
      return (b.critical * 1000 + b.high * 100 + b.medium * 10 + b.low)
           - (a.critical * 1000 + a.high * 100 + a.medium * 10 + a.low); });
    DATA.fetchedAt = new Date().toISOString();
    recomputeSlaSummary();
    ALL_SUMMARY = DATA.slaSummary;
    applyScope();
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

applyScope();
renderAll();
</script>
</body>
</html>
"""

out.write_text(HTML.replace("__PAYLOAD__", payload))
print("wrote %s (%.1f KB)" % (out, out.stat().st_size / 1024))
