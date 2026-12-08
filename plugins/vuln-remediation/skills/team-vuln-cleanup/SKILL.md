---
name: team-vuln-cleanup
description: Use when asked to run a vulnerability cleanup, vuln sweep, or Dependabot triage across a whole team's services rather than one repo — "clean up our vulns", "fix the open high/crits across my services", "run the team vuln sweep", "what's outstanding in the vuln channel". Also use when a scheduled vuln-report Slack post needs to be turned into actual fixes.
---

# Team Vuln Cleanup

Fan a team-wide Dependabot cleanup across the services that report to the team's vuln channel: derive the repo list from the reporting workflow, pull live alerts, dedupe by CVE, then dispatch one worktree subagent per repo that invokes `/fix-vuln` (which gates on `/test-coverage` at its Step 4.5).

**This skill orchestrates. It does not fix anything itself.** Every code change happens inside a per-repo subagent running `/fix-vuln`. Your job is deriving the worklist, spotting cross-repo structure the per-repo agents can't see, and verifying their work.

## Org configuration

Anything company-specific in this skill is a `{{TOKEN}}`: `{{VULN_SLACK_CHANNEL}}`, `{{SECURITY_SCAN_WORKFLOW}}`,
`{{GITHUB_ORGS}}`, `{{REPOS_ROOT}}`, `{{PLATFORM_BOM_REPO}}`, `{{DEPLOY_CONFIG_REPO}}`, `{{BRANCH_PREFIX}}`.

Read `~/.claude/org-config.md` the first time you hit one in a run. If it doesn't exist or is missing the key
you need, ask the user for that single value, use it, and offer to append it — never guess a channel ID, repo
path, org name, or ticket key. A token whose concept doesn't exist at your org (no shared platform BOM, no
separate deploy-config repo) means: skip the step that uses it and say you skipped it.

## The channel is the source of truth, not a document

The team's services are whichever repos post to Slack channel `{{VULN_SLACK_CHANNEL}}`. That set changes when someone adds or removes the reporting workflow, and no document tracks it reliably.

**Derive it at runtime, every run:**

```bash
gh search code '{{VULN_SLACK_CHANNEL}}' --owner <org> --limit 50 --json repository,path
```

Run it once per org in `{{GITHUB_ORGS}}`. An unscoped search also matches repos outside your orgs that mention the ID.

Each hit is a scheduled workflow calling `{{SECURITY_SCAN_WORKFLOW}}` with the channel ID as an input. The repos owning those hits are the worklist. If the count differs from the last run, say so and show the list — a new repo means someone onboarded a service, a missing one means someone dropped it. Don't silently reconcile to the count you expected.

**Forbidden as the source of the repo list:** a wiki page, a KB page, a ticket's scope section, your memory, or this file. All of them drift, and a repo missing from the list is a vuln that never gets fixed. Names from those sources are a cross-check *after* the search, never a substitute for it.

Take each repo's org from the search result.

## Alert data must be live

```bash
gh api "repos/<org>/<repo>/dependabot/alerts?state=open&severity=high,critical&per_page=100" \
  --jq '.[] | "\(.security_advisory.severity)\t\(.dependency.package.name)\t\(.security_advisory.cve_id)\t\(.security_vulnerability.first_patched_version.identifier // "NO FIX")"'
```

Run this per repo and work from the output. A KB snapshot, a Slack post from last week, or a prior run's table is **stale by construction** — Dependabot alerts open and auto-close daily. Writing the query and then reasoning from a remembered list is the single most likely way to get this whole task wrong: you will plan fixes for CVEs that closed weeks ago and miss the ones that opened yesterday.

Repos returning 0 are skipped — name them as skipped-clean in the report, don't omit them.

## Build the dedupe matrix before dispatching anything

Group the live alerts by `CVE + package` across all repos. This is the one piece of analysis no per-repo subagent can do, and it's why this skill exists rather than just running `/fix-vuln` once per repo.

For each CVE appearing in 2+ repos, classify **each repo's fix shape separately** — same CVE does not mean same fix:

| Repo state (grep the pom) | Fix shape |
|---|---|
| Hard version property (`<foo.version>1.84</foo.version>`) + `<dependencyManagement>` entry | Per-repo: bump or delete the override |
| No override, dep managed by the platform BOM, and the repo is within a minor/patch jump of the release that ships the fix | Platform BOM bump |
| No override, but the repo's platform BOM is majors behind the release that ships the fix | Per-repo `<dependencyManagement>` override at the patched version. A multi-major bump is a migration, not a vuln fix — don't smuggle one in. Note the debt separately. |
| No root-pom match, multi-module | Transitive — subagent must discover which module pulls it |

Read each repo's current platform BOM version before assigning a shape; the property name often varies per repo (`platform.version`, `platform-bom.version`, …), so grep for a loose pattern (`plat.*version`) rather than one spelling.

**Read every pom from `origin/main`, never from the local working tree.** Local checkouts are routinely tens of commits stale and sometimes sitting on an unrelated feature branch, so a working-tree grep reports versions that no longer exist:

```bash
git -C {{REPOS_ROOT}}/<repo> fetch origin -q
git -C {{REPOS_ROOT}}/<repo> show origin/main:pom.xml | grep -nE 'plat.*version|<component>'
```

Before trusting any number, print the drift so you can see whether you're reading fiction:

```bash
git -C {{REPOS_ROOT}}/<repo> rev-parse --abbrev-ref HEAD
git -C {{REPOS_ROOT}}/<repo> rev-list --count HEAD..origin/main
```

This is not a theoretical risk — it is the single most likely way to produce a confidently wrong matrix, because a working-tree grep succeeds and returns a plausible version number. A stale read can invert a repo's entire fix shape: a repo the working tree shows as majors behind (→ "use a per-repo override") may be one minor behind on `origin/main` (→ "bump the platform BOM"). Every version, property name, and **line number** you hand to a subagent must come from `origin/main`.

While checking, note any existing override carrying a removal condition (e.g. "Remove when the platform BOM ships jetty >= X"). If the bump satisfies it, dropping that override belongs in the same PR — but only when the condition is actually met, and never comment the new pin.

**The trap this table exists for:** a repo pinning the vulnerable version via its own property **stays vulnerable after an upstream platform BOM bump** — its override wins. "One shared fix covers all of them" is wrong whenever any repo in the group has a hard pin. Check every repo in the group for an override before calling a fix shared.

Check whether the platform BOM already ships the patched version before planning any per-repo pin:

```bash
git -C {{PLATFORM_BOM_REPO}} fetch --tags -q
git -C {{PLATFORM_BOM_REPO}} grep -i <component> origin/main -- '*.toml' '*.xml' '*.gradle*'
```

If it does, the repos *without* overrides get a platform BOM bump and the repos *with* overrides get their override removed — two different fix shapes for one CVE. Say that explicitly in the plan.

## Repos are already cloned

Team repos live in `{{REPOS_ROOT}}/<repo-name>`. Confirm with `ls -d {{REPOS_ROOT}}/<repo>` before dispatching.

Check for leftover worktrees from earlier sweeps before dispatching — `git -C {{REPOS_ROOT}}/<repo> worktree list`. A stale worktree with no open PR is abandoned work; a fresh dispatch must not reuse or branch off it. Report what you found and let the new subagent create its own.

**Never `git clone`.** A missing directory means the checkout is genuinely absent — surface it and ask; do not clone into a guessed path. When a dispatched subagent needs the platform BOM or deploy-config repo, hand it the real `{{PLATFORM_BOM_REPO}}` / `{{DEPLOY_CONFIG_REPO}}` path in the prompt so it doesn't go hunting.

## Get the Jira ticket(s) before dispatching

`fix-vuln` Step 0 requires a ticket and will not proceed without one. Ask the user for the ticket per repo, or one ticket covering the sweep, **before** fanning out — a subagent that hits Step 0 without a ticket either stalls or invents one.

Do not infer a repo→ticket mapping from ticket history or memory, and never improvise a key (`SEC-1234-repo-name` is not a ticket). Branch names use the `{{BRANCH_PREFIX}}<ticket>` prefix.

## Dispatch: one worktree subagent per repo

Present the matrix and the plan to the user, get a go-ahead, then dispatch. Each subagent gets `isolation: "worktree"` with `name` set to the ticket key (or `<ticket>-<repo>` when one ticket covers several repos — never omit `name`).

Each dispatch prompt must carry, concretely:
- repo path under `{{REPOS_ROOT}}`, org/repo, and ticket key
- the exact CVE list and patched version for *that* repo, from the live query
- the fix shape from the matrix, and why (e.g. "this repo pins `<bcprov-jdk18on.version>` at 1.84 — the override is what's holding it back; the platform BOM already ships the patched version")
- an instruction to invoke `/fix-vuln`, and to stop before push/PR
- the real `{{PLATFORM_BOM_REPO}}` path if a platform BOM bump is in scope

**Required of every subagent, stated in its prompt:** invoke `/fix-vuln`, let it run its Step 4.5 `/test-coverage` gate, and return (a) the `Invoked /test-coverage …` line, (b) `/test-coverage`'s `Overall status` line and any 🧪/🔒 rows, (c) the full `git diff`, (d) the worktree path. A report missing the test-coverage evidence is an incomplete report — send it back rather than accepting it.

Subagents may be blocked on `mvn`/`git`/`gh` if the permission allowlist doesn't cover them. If several come back blocked rather than done, stop fanning out and tell the user which permissions to add — don't work around it by doing the fixes yourself in the main session.

## Verify every subagent's work yourself

Never accept a subagent's "done". For each returned worktree:

1. Read the diff yourself — `git -C <worktree> diff`. Confirm it changes what the matrix said it should and nothing else.
2. Confirm the vulnerable version is actually gone: `mvn -q dependency:tree -Dincludes=<group>:<artifact>` in the worktree.
3. Confirm the `/test-coverage` evidence is present and its status is acceptable per `fix-vuln`'s Step 4.5 gate table.
4. Cross-check the diff against the dedupe matrix — if two repos got structurally different fixes for the same CVE, confirm that was intended rather than one agent improvising.

A subagent claiming `/fix-vuln` ran without the `Invoked /test-coverage` line means the gate was skipped. Re-dispatch that repo; do not launch it yourself and do not paper over it.

## Push and open PRs — no per-repo confirmation

**Push every verified branch and open its PR, then output the PR links.** The go-ahead the user gave on the plan covers this: they do not want to be asked per repo. This is a deliberate carve-out from `fix-vuln`'s ask-before-push rule — it applies to this sweep only, and only to branches that have passed the verification step above.

**Verification is the gate, not the user.** A branch is pushable when: you have read its diff yourself, the dependency tree proves the vulnerable version is gone, and `/test-coverage` produced no ❌ row attributable to the change. Anything failing that does **not** get pushed — report it as blocked and say why.

`PARTIALLY TESTED — coverage gaps` and `PARTIALLY TESTED — blocked on credentials` both still get pushed; carry their 🧪 and 🔒 rows into the PR body instead. A missing local credential is not a reason to withhold a PR whose diff is verified — CI runs with real credentials.

Per repo:

```bash
git -C <worktree> push -u origin <branch>
gh pr create -R <org>/<repo> --title "<TICKET> Fix vulnerability findings" --body "<body>"
```

Re-check the base before pushing — if `origin/main` moved during the sweep, rebase and re-run the dependency-tree check before opening the PR. A stale base makes the PR diff show unrelated commits.

The PR body must carry: the CVE table (CVE, severity, package, patched version), what changed and why, the `/test-coverage` `Overall status` line, and any 🧪 / 🔒 rows verbatim.

Do not merge, do not close anything, do not comment on Jira without asking — the go-ahead covers push and PR creation only.

Leave the worktrees in place after pushing; they're the evidence until the PRs merge.

## Report

```
## Vuln Cleanup — <date>

Repos derived from {{VULN_SLACK_CHANNEL}}: <n> (<list>)

### Dedupe matrix
| CVE | Sev | Package | Patched | Repos affected | Fix shape per repo |

### Per-repo outcome
| Repo | CVEs | Fix | /test-coverage | Diff | Awaiting |

### Skipped — clean
- <repo> — 0 open high/crit

### Blocked
- <repo> — <no vendor fix / credentials / needs base-image publish>

### Pull requests opened
1. <repo> — <PR URL>
...
```

**Always end the report with the PR links**, one per pushed repo, as full URLs. This is the deliverable the user is actually after — a table without the links is an incomplete report. Any repo that was verified but *not* pushed goes in the Blocked bucket with the reason, never silently omitted from the link list.

## Red flags — stop and restart the step

- About to name the services from a wiki page, KB page, or memory → run the code search.
- About to reason from alert data you didn't pull this session → re-run the `gh api` query.
- About to say "one platform BOM bump fixes all of these" → check every repo in the group for a hard version override first.
- About to grep a pom in a local checkout for a version or line number → read `origin/main:pom.xml` instead; the working tree is probably stale.
- A subagent reports that a version, path, or line number in its brief was wrong → believe it, re-derive from `origin/main`, and check whether the same staleness corrupted the *other* repos' briefs before they finish.
- About to `git clone` a team repo → it's already under `{{REPOS_ROOT}}`.
- About to dispatch without a ticket, or with a ticket you inferred → ask the user.
- About to accept "done, tests pass" with no `Invoked /test-coverage` line → incomplete; send it back.
- About to fix a repo yourself because its subagent got permission-blocked → surface the permission gap instead.
- About to ask the user whether to push each verified branch → don't; the plan go-ahead covers it. Push and report the links.
- About to withhold a PR because `/test-coverage` said `PARTIALLY TESTED` → only ❌ rows block a push. Coverage gaps and missing local credentials go in the PR body.
- About to finish the report without the PR URLs → the links are the deliverable; add them.

## Common mistakes

- Reconciling a search result to the repo count you expected instead of flagging the change.
- Hardcoding `mvn verify` or a remembered test count per repo — `/test-coverage` discovers each repo's real mechanisms; asserting them from memory produces a confident wrong report.
- Treating sibling services as interchangeable because they share CVEs — they differ in build layout (some are multi-module) and in whether they override the dep.
- Letting one subagent's platform BOM bump land while another repo's hard pin silently keeps the CVE open.
- Omitting clean repos from the report, so a later reader can't tell whether they were checked or missed.
