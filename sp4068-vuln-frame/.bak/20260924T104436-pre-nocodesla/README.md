# SP-4068 security alert dashboard

Open alert counts for every repo tracked under
[SP-4068](https://clearme.atlassian.net/browse/SP-4068), rendered as a self-contained
HTML dashboard for frame.clearme.com. Three GitHub sources, gathered per repo:

| Source | What it is | How it gets fixed |
|---|---|---|
| Dependabot | vulnerable third-party dependencies, severity from the advisory | version bump |
| Code scanning | CodeQL findings in first-party code, CodeQL's security severity | change the code |
| Secret scanning | credentials committed to the repo | rotate the credential |

They do not overlap, so the three totals add up rather than double-count.

## Files

| File | Role |
|---|---|
| `repos.txt` | `owner/repo\|SP-1234,SP-5678` — the 24 tracked repos and their child tickets |
| `fetch-vulns.sh` | queries all three alert feeds per repo, writes `data.json` |
| `build-frame.py` | renders `data.json` into a standalone `index.html` |
| `refresh.sh` | fetch + build + replace the frame's content in place |
| `.slug` | the frame slug, written on first upload; `refresh.sh` updates that frame |

## First upload

```bash
FRAME_PAT=$(cat ~/.frame-token) ./refresh.sh
```

That fetches fresh counts, rebuilds, uploads a new frame, records the slug in
`.slug`, and prints the URL.

## Refreshing later

Same command — once `.slug` exists it replaces that frame's content instead of
creating a new one, so the URL stays stable:

```bash
FRAME_PAT=$(cat ~/.frame-token) ./refresh.sh
```

Then reload the frame in the browser.

## Remediation SLA

The top section scores the **Security First** Engineering Principle: *100% of Criticals
and Highs within SLA* is Green, 90% Yellow, below that Red.

Limits live in one place — `SLA_CRITICAL` / `SLA_HIGH` / `SLA_MEDIUM` / `SLA_LOW` at the
top of `fetch-vulns.sh`, overridable from the environment:

```bash
SLA_CRITICAL=7 SLA_HIGH=14 ./fetch-vulns.sh
```

Source of truth is the **Vulnerability and Patch Management Guide V3.1** (2026-08-27):
Critical 7, High 14, Moderate 90, Low 120. Its Record of Changes dates the SLA revision
to V3.0 on 2026-07-10 — Critical and High were cut there (30→7, 60→14), Moderate and Low
left unchanged.

**Do not read limits off the Engineering Principles goals table, the TEC "Vulnerability
and Patch Management" page, or the "SLAs, KPIs, and KRIs" page.** All three still print
the superseded 30/60 (and a Zero Day 15 row that no longer appears in V3.1).

Two neighbouring tables that are *not* SLAs:

- **JSM extension maximums** — Critical 30, High 90, Medium 180, Low 365. The longest
  extension you may request on the exception form, not a remediation window. The
  Critical 30 here is the number most often mistaken for the old SLA.
- **CLEAR1 Gov** — Critical *or* High 30, Moderate 90, Low 180, with CISA KEV due dates
  overriding when stricter. Applies to Gov in-boundary components; every repo in
  `repos.txt` is commercial, so the commercial table is the right one here.

The `confirmed` map in `SLA_JSON` drives a `?` marker in the UI. All four are currently
`true`; set one to `false` if a limit ever comes into question again.

### What a breach does and does not do

Breaching does **not** raise severity and does **not** start a new window. Severity is
CVSS-derived (plus threat-intel and environmental modifiers) and set at assessment; a
Moderate past 90 days stays a Moderate and is simply out of SLA until fixed. What
escalates is attention — Vulnerability Management tracks out-of-SLA findings and
escalates them to the owning team. A new deadline exists only through an approved JSM
*remediation deadline extension*; severity changes only on reassessment (disputed
rating, or a material change in exploitability, exposure, scope, ownership or controls).

The dashboard therefore models a flat per-severity clock with no escalation, which
matches policy. It does **not** know about approved extensions or accepted risks, so a
finding with a granted extension still shows as breached.

Age is `now - created_at` floored to whole days, so an alert sitting exactly on its
limit is still within SLA. `created_at` is when GitHub first raised the alert, not when
work started, and a dismissed-then-reopened alert keeps its original date — ages here
are the pessimistic reading.

Secret scanning has no severity, so committed credentials are measured against the
Critical clock and kept out of the headline figure. They rank by validity instead —
see [Where secrets queue](#where-secrets-queue).

### Two implementations, kept in sync

The SLA maths exists twice: in `jq` inside `fetch-vulns.sh` for the shell rebuild, and
in JS (`slaRollupJs` / `recomputeSlaSummary`) inside the page for the in-browser Refresh
button. **Change both together**, then cross-check they agree:

```bash
python3 -c "import re,pathlib; h=pathlib.Path('index.html').read_text(); \
  pathlib.Path('/tmp/frame-check.js').write_text(max(re.findall(r'<script>(.*?)</script>',h,re.S),key=len))"
node --check /tmp/frame-check.js
```

`breachesScored` is deliberately a separate list from `breaches`: filtering the
truncated top-5 `breaches` would hide a crit/high breach behind five older Mediums and
rank a repo by a severity that isn't scored. Both lists, and `slaSummary.breachedRepos`
that `breachesScored` feeds, are still computed but nothing renders them — the work queue
ranks repos itself, from `r.sla` and `r.code.sla`, with no truncation. Leave them in
`data.json`: they are the only record of *which* package and GHSA is behind a rank, and
a drilldown needs that.

## The work queue

Every repo appears exactly once, in one chart, ordered so the top row is the work to
pick up first. Earlier versions drew a repo three times — once per feed — plus a fourth
time in the SLA breach panel. `renderQueue` replaced all four.

One row per repo, all 24, including the ones with nothing open. Columns: name, the
segmented bar, the out-of-SLA total, `Crit High Med Low`, then `Code` and `Secrets`, then
Open. No rule divides the severity columns from the two feed columns — the header labels
carry that split.

`Crit High Med Low` is the full severity breakdown — Dependabot and CodeQL summed, since
they share one scale — and it plus Secrets foots to Open. `Code` and `Secrets` are
*of-which* columns on top of that, there because `myclearme`'s 16 alerts being 4
Dependabot and 12 CodeQL was otherwise invisible. **Dependabot has no column**: it is
Open − Code − Secrets, and a fourth number that just made the row add up twice was not
worth the width.

That leaves one gap. A repo whose Dependabot fetch failed has no cell to report it in,
and its zeros would look like clean severity counts, so `renderQueue` puts a `dep ?` flag
beside the repo name instead. No repo hits it today.

Repos with nothing open are rows too, not a footnote. They used to be collapsed into a
`+ 1 clean` note beside the totals; a row of dashes says the same thing without asking
anyone to read a sentence, and `clear-care-ui`'s `n/s` under Code only shows up that way.

**The severity cells are plain open counts.** They carried a `late / open` split at one
point and it was five columns repeating what the bar and the Late column already say.
Out-of-SLA numbers belong in exactly two places: the segmented bar and its total.

**The bar is segmented, one fill per severity, out-of-SLA counts only**, on a scale
shared by every row — 0 to the largest single repo's out-of-SLA total, not printed
anywhere, because the count sits beside the bar. Segment order is fixed: critical, high,
medium, low. A repo with nothing late gets no fill.

Stacking adjacent hues is a compromise — critical red, high orange and medium yellow do
not clear colorblind separation floors as touching fills. Three things mitigate it, so
keep all three: a 2px surface gap between segments, the column headers carrying glyph +
name as the legend, and a `title` on each segment naming its tier and count. The plain
severity numbers sit in the same row, so nobody has to read length to get a value.

**Ranking is lexicographic, not a weighted sum.** Compare late Criticals, then late
Highs, then Mediums, then Lows, then worst breach age, then open count. One late
Critical therefore outranks forty late Mediums, and no pile of late Lows ever promotes a
repo past a Critical. A weighted score would have let volume drown out severity, which
is the opposite of what the page is for.

`queueRank` and `qbar` both read `q.tiers`, not the display cells, because secrets do
not rank where they are measured — see below.

### No prose on the page

**The page carries numbers and labels. Nothing else.** No caption under the chart, no
explanatory paragraph under the SLA panel, no footnote block, no key line, no subtitle on
any heading, no descriptive strapline under the title. Section headings are bare labels;
`REMEDIATION SLA` and `ALERT SOURCES` are all that is left of them, and the chart's own
headline replaces a `WORK QUEUE` label. A card's supporting line is counts only —
`23 of 24 repos`, not `23 of 24 repos affected · vulnerable dependencies`.

The bar has no printed scale caption either. It is one shared scale across all rows and
the out-of-SLA number sits right next to it, so the caption was restating the column.

**This is deliberate, and it is why this README is long.** Everything the page used to
spell out — SLA provenance, what breaching does and does not do, zero versus unscanned,
the secret-validity tiering, what `—` and `n/s` mean — lives here instead. Do not migrate
it back onto the page.

The only place an explanation may live on the page is a `title` attribute, which costs no
pixels: the segment tiers, the `codeql n/s` flag, and `secretWhy`'s validity split all use
one. If a rule needs more than a `title`, it belongs in this file.

### The queue is the only chart

There is no second view. An **All repos** table used to sit below the queue holding the
same numbers plus per-feed columns; it was deleted, along with `renderTable`, `cols`,
`srcCell` and the three per-feed URL helpers. The queue carries every repo and every
severity, so a table below it was the same data twice.

**Nothing renders below the chart.** Page order is header, SLA tiles, the within-SLA
panel, the Alert sources cards, the severity chips, then the queue. Put new metrics above
the queue. If something has to go below it, it is the wrong thing to build.

The dropped table was also the accessibility table view, so the queue has to be one on
its own — which it is: every severity count is printed as a number in its own column, so
colour never carries a value by itself. **Keep the numeric columns.** If they ever get
compressed into the bar to save width, the chart loses its table view.

### Where secrets queue

Committed credentials carry no severity, so they are **measured** against the Critical
clock. They do not **rank** there. GitHub's validity check decides the tier: live at
Critical, unverified at Medium, revoked at Low (`SECRET_TIER`, reusing the existing
`VALIDITY` mapping).

The split is load-bearing. Every secret alert in the repos tracked here is revoked or
unverified and years past the 7-day clock. Ranking them all as Criticals sorted
`delta-service` — two revoked AWS keys — above `camp-bff`'s 61 late Highs, which is
wrong about what to do first.

Validity is per repo, not per alert: `data.json` carries validity counts and an
`overSla` count but not the cross of the two, so the worst validity present sets the
tier for all of that repo's late credentials.

A repo's late credentials therefore land in whichever bar segment their tier owns —
`obelisk-server`'s two unverified keys sit inside its medium segment, not in a segment
of their own. The Secrets column stays a plain count, and `secretWhy` puts the
validity split and the tier in the cell's `title`.

## Secret values never leave here

GitHub returns the leaked credential itself in `.secret` on every secret scanning
alert. The frame is published **public**, so `fetch-vulns.sh` lifts out only counts,
secret type display names and validity — `.secret` is never written to `data.json` and
so can never reach the page. Keep it that way if you extend the secret fetch.

## Zero versus unscanned

An empty count means GitHub looked and found nothing. That is not the same as never
having looked, and the dashboard keeps them apart:

Three glyphs, and they are not interchangeable:

| | Means |
|---|---|
| a number | GitHub looked and found that many |
| `—` | GitHub looked and found none |
| `n/s` | GitHub never looked — unknown, **not** clean |
| `?` | the feed errored, so we could not read it; it may have findings |

- **Dependabot** is on for every tracked repo, so `—` means clean.
- **Code scanning** needs a completed CodeQL analysis. Repos without one return
  `404 no analysis found`, are recorded as `state: "never-run"` and read `n/s`. Today
  that is `clear-care-ui`.
- **Secret scanning** returns `404` when disabled or unreadable; `state` captures which,
  and the reason goes in the cell's `title`.

`qcell` is the single place this is decided. It splits `never-run` from every other
non-ok state on purpose — collapsing an error into `n/s` would claim GitHub never looked
when it did and we simply could not read the answer.

Collapsing any of these to a plain `0` would report an unscanned repo as a clean one,
which is the one mistake this dashboard must not make.

## The severity filter

The chips toggle each severity in and out of every **Dependabot and code scanning**
figure: the queue's column, its bar segment, the out-of-SLA count, the totals row, the
heading and the tooltips. Hiding low subtracts its alerts from the totals rather than
just greying the column out, and drops it from the ranking.

The four SLA breach tiles and the "Within SLA by severity" panel read `slaSummary`, which
the chips do not touch. Those figures score the Security First goal, which is fixed at
Critical and High — a chip should not be able to move the number a stakeholder reads.

Code scanning shares Dependabot's four-level scale, so the same chips drive it. CodeQL
findings with no security severity are quality findings; they are held out of every
severity figure and counted separately on the Code scanning card.

**Secret scanning is never filtered** — a committed credential has no severity. Its
stand-in is GitHub's validity check (live / unverified / revoked), and a repo takes the
worst validity present, so one live credential in a mixed group is never hidden behind
a milder label. Hiding Critical still leaves live secrets ranking at the Critical tier;
the tier they queue in is a property of the credential, not of which columns you are
looking at.

The choice is stored per browser in `localStorage` under `sp4068-sev-hidden`, so it
survives reloads and is not baked into the published file — everyone else still gets
all four severities by default.

While anything is hidden the page says so twice: a line next to the chips naming what
is excluded and how many alerts that is. That one line survived the prose cull on purpose
— a filtered total screenshotted into a ticket should never be mistakable for the real
one. `renderMeta` used to carry a second, unfiltered figure; the chips' own note is now
the only warning, so do not delete it.

Severity counts in `data.json` are untouched; each repo's stored `total` stays the sum
of all four. The filter only affects display.

## The Refresh button

The button in the page tries a real GitHub API call and re-renders in place. That
works when you open `index.html` locally (it prompts once for a GitHub token and keeps
it in that browser's localStorage). The token needs `repo`, or `security_events` plus
`secret_scanning_alerts`, to read all three feeds.

**Inside a frame it cannot work.** Frames are served sandboxed with
`connect-src 'none'`, so page JS has no network access at all. The button detects
the failure and shows the local refresh command plus a Reload button instead.

## Scope notes

- Counts are **alerts, not distinct packages, rules or credentials** — one vulnerable
  dependency, one bad rule or one leak can raise several.
- Repos span two orgs: `secureidentity` and `unrestrictedidentity`.
- `myclearme-bff` → renamed `myclearme`.
- `mobile-proxy` is read from `unrestrictedidentity`; the `secureidentity` copy is
  archived and GitHub serves no alerts for archived repos.
- `hawaiian-service` (SP-4256) exists in neither org — `airport-hawaiian-service` covers it.
- Org-wide alert endpoints 404 for this account (they need org owner or security
  manager), so counts are gathered per repo — 3 feeds × 24 repos, 6 repos at a time,
  about 8 seconds end to end.

## Requirements

`gh` authenticated with access to the repos, plus `jq` and `python3`.
