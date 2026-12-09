#!/usr/bin/env python3
"""Send data.json to Datadog as sp4068.* gauges for the SP-4068 Datadog dashboard.

Every series is sent on every run, zeros included, so a widget reading the `last`
value always sees the current state rather than whatever a repo last reported.

Usage: push-datadog.py [data.json] [--dry-run]
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import time

DIR = pathlib.Path(__file__).resolve().parent
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DRY = "--dry-run" in sys.argv
data = json.loads(pathlib.Path(args[0] if args else DIR / "data.json").read_text())

SEV = ["critical", "high", "medium", "low"]
NOW = int(time.time())
series = []


def tag(v):
    return str(v).replace(",", "_").strip()


def gauge(name, value, tags):
    series.append({"metric": name, "type": 3,
                   "points": [{"timestamp": NOW, "value": value}],
                   "tags": [f"{k}:{tag(v)}" for k, v in tags.items()]})


def bucket(r, k):
    return next((b for b in r.get("sla") or [] if b["key"] == k), None)


def queue_key(r):
    """Mirrors the page's byQueueRank: late counts compared tier by tier, then the
    oldest late alert, then open total, then name."""
    late = [(bucket(r, k) or {}).get("breached", 0) for k in SEV]
    worst = [b["worstDays"] for k in SEV
             if (b := bucket(r, k)) and b["breached"] and b.get("worstDays") is not None]
    opened = sum(r.get(k, 0) + r["code"].get(k, 0) for k in SEV) + r["secrets"]["total"]
    return ([-n for n in late] + [-(max(worst) if worst else 0), -opened],
            r["repo"].split("/")[1])


ranked = sorted(data["repos"], key=queue_key)

for pos, r in enumerate(ranked, 1):
    code, sec = r["code"], r["secrets"]
    base = {
        "repo": r["repo"],
        "jira": (r.get("jira") or "none").split(",")[0],
        "code_scan": code["state"],
        "dep_scan": "error" if r.get("error") else "ok",
        "secret_scan": sec["state"],
    }
    for k in SEV:
        gauge("sp4068.open", r.get(k, 0), {**base, "feed": "dependabot", "severity": k})
        gauge("sp4068.open", code.get(k, 0), {**base, "feed": "code", "severity": k})
        b = bucket(r, k) or {}
        gauge("sp4068.late", b.get("breached", 0), {**base, "severity": k})
    gauge("sp4068.open", sec["total"], {**base, "feed": "secret", "severity": "none"})
    for v in ("active", "unknown", "inactive"):
        gauge("sp4068.secret.validity", sec.get(v, 0), {**base, "validity": v})
    worst = [b["worstDays"] for k in SEV
             if (b := bucket(r, k)) and b["breached"] and b.get("worstDays") is not None]
    gauge("sp4068.late.worst_days", max(worst) if worst else 0, base)
    gauge("sp4068.queue.position", pos, base)

for s in data["slaSummary"]["bySeverity"]:
    t = {"severity": s["key"]}
    gauge("sp4068.org.sla.limit_days", s["limit"], t)
    gauge("sp4068.org.sla.total", s["total"], t)
    gauge("sp4068.org.sla.within", s["within"], t)
    gauge("sp4068.org.sla.breached", s["breached"], t)
    gauge("sp4068.org.sla.worst_days", s["worstDays"] or 0, t)
    gauge("sp4068.org.sla.repos_breached", s["repos"], t)

limits = data["sla"]
for a in data.get("alerts", []):
    lim = limits.get(a["sev"])
    gauge("sp4068.alert.age_days", a["days"], {
        "repo": a["repo"],
        "feed": a["src"],
        "severity": a["sev"],
        "subject": a.get("pkg") or a.get("rule") or a.get("type") or "unknown",
        "advisory": a.get("ghsa") or "none",
        "sla_days": lim,
        "over_sla": "true" if lim is not None and a["days"] > lim else "false",
        "alert_url": a["url"],
    })

print(f"{len(series)} series from {len(ranked)} repos, {len(data.get('alerts', []))} alerts",
      file=sys.stderr)
if DRY:
    json.dump({"series": series}, sys.stdout, indent=1)
    sys.exit(0)

for i in range(0, len(series), 500):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"series": series[i:i + 500]}, f)
    subprocess.run(["pup", "--no-agent", "metrics", "submit", "--file", f.name],
                   check=True, stdout=subprocess.DEVNULL)
    pathlib.Path(f.name).unlink()
print("submitted to Datadog", file=sys.stderr)
