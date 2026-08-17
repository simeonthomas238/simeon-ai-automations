---
name: fix-vuln
description: Use when remediating security vulnerabilities in a Java service — the user pastes a Dependabot alert URL or alert-list URL, names one or more CVEs/GHSAs, shares Wiz findings, or asks to "fix vulns" / "fix the highs" / "patch the Dependabot alerts" in a Java repo.
---

# Fix Vulnerability

You are remediating one or more security vulnerabilities in a Java service. **Group compatible fixes together — never one PR per CVE.** That creates noise and makes review harder. Triage first (Step 1.5), then apply everything that can land together.


## Org configuration

Anything company-specific in this skill is a `{{TOKEN}}`: `{{ARTIFACT_REPO_BASE}}`, `{{CONTAINER_REGISTRY}}`,
`{{GITHUB_ORGS}}`, `{{PLATFORM_BOM_REPO}}`, `{{PLATFORM_PACKAGE_PREFIX}}`, `{{EVENT_SCHEMA_ARTIFACT}}`,
`{{BASE_IMAGES_REPO}}`, `{{DEPLOY_CONFIG_REPO}}`, `{{ARGOCD_SERVERS}}`, `{{VULN_EPIC}}`, `{{SECURITY_BOT}}`.

Read `~/.claude/org-config.md` the first time you hit one in a run. If it doesn't exist or is missing the key
you need, ask the user for that single value, use it, and offer to append it — never guess a hostname, repo
path, org name, or ticket key. A token whose concept doesn't exist at your org (no autofix bot, no vuln epic,
no separate deploy-config repo) means: skip the step that uses it and say you skipped it.

## Minimize the total number of PRs

The objective is the **fewest PRs that ever exist** for this remediation — not the fewest open at any one moment. There are two ways to get this wrong, and the second is the one that actually happens:

- **Too many at once:** five PRs opened simultaneously dumps five reviews and five merges on the user in one go.
- **Too many in total:** splitting fixes that could have shipped together turns one review into three, spread across three round trips, and re-runs the same verification suite each time.

The default is therefore **one PR containing every Bucket A fix**, however many alerts that covers. Twenty alerts in a single PR with one green CI run is the target outcome, not something to apologize for.

### What one invocation produces

1. The **remaining critical/high count**, read live from the API — never from memory or an earlier round's notes. Always say "critical/high" when quoting it, so it is never mistaken for the repo's total.
2. **One PR containing every Bucket A fix that no split rule separates.**
3. If a split rule in Step 1.5 fired, the **deferred groups listed in order**, plus a "paste the link again after this merges" hand-off naming what comes next.
4. If no split rule fired, state that explicitly: this PR is the entire remediation and there is no next round.

An additional PR comes into existence **only** because a rule in Step 1.5's *Split only when* fired, and each of those rules is keyed to something observable in the resolved alert data or the diff. Nothing else creates one — not alert count, not severity mix, not a sense that the diff is getting large.

### Never more than one of your own PRs open at a time

When a split rule does fire, **sequence the groups — do not open them in parallel.** Open group 1; after it merges, rebuild group 2 against the new main. Step 1.4 enforces this.

That is the constraint worth keeping. It prevents the simultaneous-PR pile-up without causing the artificial splitting that a one-PR-per-round rule produces.

### Red flags — you are about to split work that should ship together

| Rationalization | Reality |
|---|---|
| "This is a lot of alerts for one PR" | Alert count is not a split rule. Twenty pins in one verified diff is one review; five PRs of four is five reviews, five CI runs, five merges. |
| "I'll ship the top-ranked group and report the rest" | Ranking orders groups that a split rule already separated. Ranking never separates anything by itself. |
| "These are different packages / different CVEs" | Neither is a split rule. Same manifest, same risk tier, same verification command → same PR. |
| "A HIGH shouldn't ride along with MEDIUMs" | Severity is not a split rule. Splitting by severity multiplies rounds and closes nothing sooner. |
| "Smaller PRs are easier to review" | A smaller *number* of PRs is easier to review. Each extra PR is another CI run, another approval, another merge. |
| "Shipping one group now gets a fix out faster" | It gets *one* fix out faster and delays every other fix by a full review cycle. |
| "I verified this group already, so I'll open it and keep going" | Verification is per-diff, not per-group. Batch everything first, then verify once. |
| "These are both risky, so each needs isolating" | Split rule 2 yields at most two groups per manifest — routine and high-risk. Risky changes batch *with each other*; only the routine/risky boundary splits. |
| "One of these might break the build, so I'll ship them separately to find out which" | Batch them and let CI tell you. A baseline build diff localises the culprit without spending a review cycle per change. |
| "The user pasted the link again, so they want a fresh single group" | Re-pasting means "continue." It authorizes the next batch, not a narrower one. |

**All of these mean: put them in the same PR.**

## Single-repo vs. batch use

This skill supports both one-off fixes in a single repo and batch remediation across many services. If you're running it for a single repository, **skip these steps**:

- **Progress-tracker review** — only relevant for multi-service campaigns that maintain a shared tracker. Ignore unless the user explicitly references one.
- **Any language assuming a shared worklist** — references to "other services", "next batch", etc. Just focus on the repo you're in.
- **Wiz MCP discovery** — only needed if you don't already know which CVE you're fixing. If the user handed you a Dependabot URL, a CVE, or a dependency name, resolve the alerts per Step 1 Option A and go straight to triage; don't open Wiz at all.
- **argocd deployment-gap checks (Step 3D)** — only relevant if you want to confirm whether a fix is already deployed. Skip unless the user asks.
- **Batch check-in (Step 6)** — only applies when working through many services in sequence.

Everything else (Step 0 setup, Step 2 classification, Step 3A/B/C fixes, artifact-availability verification, platform-BOM guidance, JUnit BOM pinning) applies equally to single-repo and batch use.

## This skill does not list specific versions on purpose

**You will not find "the latest version of X" anywhere in this document.** Every version-anchored claim that has ever lived here (platform BOM N.N.N, JUnit N.N.N, netty 4.1.x, etc.) goes stale within weeks and biases the reader toward bumping to a stale target instead of looking up what's actually current. The version anchor causes the failure: when a version appears in the doc, it gets used as the answer instead of as a hint to go check.

For every version decision, you are required to look it up at runtime:

1. **Org-internal libraries** (your shared platform BOM, team BOMs, a corporate parent POM): clone or `cd` to the source repo, `git fetch --tags`, list tags with `git tag -l "<major>.*" | sort -V | grep -v SNAPSHOT | tail -5`, then `gh release view <latest>` to read what each recent release shipped (security bumps, breaking changes).
2. **External libraries** (netty, jackson, JUnit, surefire, etc.): check the project's GitHub releases or Maven Central — do not rely on memory.
3. **Verify availability in your org's artifact proxy** (`{{ARTIFACT_REPO_BASE}}`) before committing a bump. Use the curl check in the artifact-availability section. `mvn dependency:resolve` alone is not sufficient.

When this skill describes a known issue ("version X of dep Y breaks tool Z"), treat it as **historical** — re-verify the issue still applies before relying on the workaround. Tooling catches up; what was true six months ago may be fixed now.

If you notice a version number, "latest", or "as of writing" sneaking back into this document during edits, delete it. Process > anchors.

## Context Management

When run in batch mode across many services, context window is the bottleneck — every token saved compounds across the campaign. Apply these rules even for a single-repo fix; they keep the conversation usable if the work expands.

### Filter command output aggressively
- `mvn dependency:tree` → always use `-Dincludes=<group>:<artifact>` or pipe through `grep <artifact>`
- `mvn test` / `mvn compile` → pipe through `| tail -20` or `| grep -E "(ERROR|BUILD|Tests run)" | head -20`
- `mvn dependency:resolve` → pipe through `| grep -E "(quarantine|403|BUILD|<artifact>)" | head -5`
- `gh run view --log-failed` → pipe through `| grep -E "(ERROR|FAILURE|Tests run|NoClassDef|Cannot)" | head -20`
- `gh pr view --json statusCheckRollup` → pipe through python to extract just name + conclusion

### Read files surgically
- After reading a pom.xml once, note line numbers of key sections (properties, dependencyManagement, dependencies). Use `offset/limit` for subsequent reads instead of re-reading the full file.
- For large files like effective POMs, always pipe through grep or python extraction.

### Use sub-agents for investigations
- When debugging CI failures or investigating breaking changes, delegate to sub-agents — they have their own context window and won't bloat the main conversation.
- **Note**: Sub-agents do NOT inherit Bash permissions from the parent conversation. They will be blocked on `mvn`, `git`, `gh`, etc. unless the user approves each one. For Bash-heavy investigations (dependency tree checks, CI log pulls), do the work directly in the main conversation instead of delegating. Sub-agents work best for read-only tasks (file reads, grep, glob).

## Prerequisites

The following CLI tools must be installed and authenticated:
- **acli** — Atlassian CLI for JIRA ticket lookups and comments. Install: https://developer.atlassian.com/cloud/acli/guides/install-macos/ then auth via OAuth.
- **argocd** — ArgoCD CLI for checking deployed versions. Install: `brew install argocd` then `argocd login <server> --grpc-web --sso`.
- **gh** — GitHub CLI for creating PRs. Install: `brew install gh` then `gh auth login`.
- **mvn** — Maven for dependency analysis and builds.

The following MCP servers should be enabled:
- **Wiz** — used in Step 1 to automatically discover vulnerabilities via `list_cloud_resources` and `list_vulnerability_findings`. Without this, you'll need to provide vuln details manually.
- **Context7** — used to look up library/framework documentation when investigating breaking API changes from dependency bumps (e.g., Gatling, Mockito). Saves time vs. manual web searches.

ArgoCD servers: take them from `{{ARGOCD_SERVERS}}` in your org config — one entry per partition if your org has more than one. Always pass `--grpc-web`.

If any tool is missing, stop and tell the user what needs to be installed before proceeding.

### Recommended Permissions

This skill runs many repeated commands across multiple services. To avoid constant approval prompts, add these to your project's `.claude/settings.local.json` under `permissions.allow`.

Replace `<your-code-root>` in the Read/Edit globs below with wherever you keep your org's repos (e.g. `~/dev`, `~/work`, `~/code`). If you don't have a single root, you can omit those two entries and approve file access per-session instead.

```json
{
  "permissions": {
    "allow": [
      "Read(<your-code-root>/**)",
      "Edit(<your-code-root>/**)",
      "Bash(mvn dependency:*)",
      "Bash(mvn compile *)",
      "Bash(mvn test *)",
      "Bash(mvn test-compile *)",
      "Bash(mvn help:*)",
      "Bash(git status*)",
      "Bash(git branch *)",
      "Bash(git checkout *)",
      "Bash(git stash *)",
      "Bash(git pull*)",
      "Bash(git diff *)",
      "Bash(git log *)",
      "Bash(git add *)",
      "Bash(git commit *)",
      "Bash(git show *)",
      "Bash(git tag *)",
      "Bash(git restore *)",
      "Bash(git push -u origin *)",
      "Bash(gh pr create *)",
      "Bash(gh pr checks *)",
      "Bash(gh run *)",
      "Bash(gh release *)",
      "Bash(acli *)",
      "Bash(grep *)",
      "Bash(find *)",
      "Bash(curl *)",
      "mcp__wiz__list_vulnerability_findings",
      "mcp__wiz__list_cloud_resources"
    ]
  }
}
```

**Intentionally excluded**: `mvn deploy`, `mvn release`, `git push --force`, `git reset --hard`, `gh pr merge`, `gh pr close` — these are destructive or publish actions that should always require approval.

**NEVER do the following without explicit human confirmation:**
- Close PRs (`gh pr close`) — even ones you created. Always show the PR title/author and ask first.
- Delete remote branches (`--delete-branch`, `git push --delete`) — never use `--delete-branch` flag at all.
- Merge PRs (`gh pr merge`) — always ask first.

## Step -1: Worktree

Before touching any files, enter an isolated git worktree named after the ticket. This must happen BEFORE any edits — the background-job harness will otherwise create a random-named worktree first.

1. **Find the ticket under your vulnerability epic first** (`{{VULN_EPIC}}`) — do not ask the user before checking. That epic has one child ticket per service, e.g. "Fix critical/high vulnerabilities in `<service-name>`". Query for it:
   ```
   acli jira workitem search --jql 'parent = {{VULN_EPIC}} AND summary ~ "<repo-name>"'
   ```
   (or the equivalent JQL via the Atlassian MCP: `parent = {{VULN_EPIC}} OR "Epic Link" = {{VULN_EPIC}}`, then match the returned summaries against the repo name). Match on the repo name inside the summary, case-insensitively — child summaries follow patterns like "Fix critical/high vulnerabilities in `<repo-name>`", "Fix critical/highs in `<repo-name>`", "Fix critical/high vulns in `<repo-name>`", or "Fix code scanning alerts in `<repo-name>`". Try the exact repo name first, then common variants (with/without a service-family prefix, hyphens vs no hyphens) if no exact hit.
   - **Exactly one match** → use that ticket, no need to ask.
   - **Zero matches, or 2+ ambiguous matches** → ask the user for the JIRA ticket.
2. **Derive the worktree name** — pass this exact string to EnterWorktree's `name` parameter: `<TICKET>/<repo-name>` (forward slashes, no other separator). When fixing multiple vulns in one PR, use the ticket alone — no alert number suffix, since the branch covers multiple alerts. Do NOT use `+`, `-`, or any other character in place of `/` between segments.
3. **Call EnterWorktree** with that name. If a worktree was already auto-created (you're already under `.claude/worktrees/`), skip this step and proceed — the branch name still matters more than the directory name.

## Step 0: Setup

1. **Confirm the JIRA ticket** gathered in Step -1. Do not proceed without one.

2. **Look up the ticket** using `acli jira workitem view <KEY>` and show the user the ticket summary and status. This confirms we're working on the right ticket.

3. **Ensure the service is on latest main**:
   ```
   git checkout main && git pull
   ```
   If there are uncommitted changes, **stop and check in with the user** before proceeding.

4. **Verify git state is clean and current**:
   - Run `git status` — check for uncommitted changes, stashed work, or untracked files from previous fix attempts.
   - Run `git log --oneline -3` — confirm HEAD matches what's on GitHub. If the local main is behind remote, `git pull` again.
   - **Do NOT trust local file contents without pulling first.** Stale local state (e.g., a `pom.xml` with a test version like `200.0.0`) will lead to wrong dependency analysis and wasted effort. Always verify against GitHub if something looks off.

5. **Check for existing PRs addressing this vuln** (applies to single-repo and batch):
   - If the user provided a CVE, run: `gh pr list --state all --search "<CVE-ID>" | head -10`
   - Also search by the affected dependency name: `gh pr list --state all --search "<dep-name>" | head -10`
   - For each hit, run `gh pr view <number> --json state,title,mergedAt,url` to determine if it's open, merged, or closed.
   - **If a PR is open**: do not open a second one alongside it. Take it to Step 1.4, which decides whether finishing that PR is the job. "The user said continue" does not authorize a parallel PR — one open at a time is the point.
   - **If a PR was merged**: check whether the fix is on the current branch (`git log --oneline | grep -i "<dep-or-cve>"`) and whether main already has the patched version (`mvn dependency:tree -Dincludes=<group>:<artifact> | grep <artifact>`). If the fix landed, report clean and stop — no further action needed.
   - **If a PR was closed without merging**: note it but continue with the normal flow.

6. **Review the progress tracker** (at the bottom of this file) before doing any Wiz discovery:
   - Check if this service already has an entry — it may be marked done, blocked, or have an existing PR.
   - If a PR exists, check its status with `gh pr view <number>`. It may have been merged, superseded, or need a rebase.
   - If the service is marked blocked, verify whether the blocker has been resolved (e.g., new base image published, upstream fix released).
   - This avoids duplicate work, re-investigating resolved vulns, or opening redundant PRs.

## Step 1: Discover Vulnerabilities

There are four ways to identify the vulns. Use whichever applies — if the user pasted a Dependabot link, that's Option A.

### Option A: User provides a Dependabot URL (most common)

A pasted Dependabot link is a complete input on its own. **Do not ask the user to paste alert details** — resolve everything from the URL.

**Never WebFetch a Dependabot URL.** GitHub serves `404` for security pages to anything but an authenticated session, so a fetch returns nothing usable even for a repo you can read. Always go through `gh api`.

Two URL shapes, both starting `https://github.com/<owner>/<repo>/security/dependabot`:

| Shape | Example tail | Means |
|---|---|---|
| Single alert | `/dependabot/265` | Fix exactly that alert, whatever its severity |
| Alert list | `/dependabot` or `/dependabot?q=is%3Aopen+severity%3Ahigh` | Fix every **open critical and high** alert in the repo |

1. **Parse the URL** into `owner`, `repo`, and (if present) the alert number — the trailing path segment after `dependabot`, ignoring any `?q=` querystring.

2. **Confirm the URL's repo matches your working directory.** If it doesn't, stop and ask — do not fix a different service than the one you're checked out in.

3. **Resolve the alerts.**

   Single alert — pull the full record:
   ```bash
   gh api repos/<owner>/<repo>/dependabot/alerts/<number> \
     --jq '{number, state, sev: .security_advisory.severity, eco: .dependency.package.ecosystem,
            dep: .dependency.package.name, scope: .dependency.scope, manifest: .dependency.manifest_path,
            id: (.security_advisory.cve_id // .security_advisory.ghsa_id),
            ranges: [.security_advisory.vulnerabilities[] | {range: .vulnerable_version_range, patched: .first_patched_version.identifier}]}'
   ```

   Alert list — enumerate, one row per alert:
   ```bash
   gh api --paginate "repos/<owner>/<repo>/dependabot/alerts?state=open&severity=critical,high&per_page=100" \
     --jq '.[] | [.number, .security_advisory.severity, .dependency.package.ecosystem, .dependency.package.name,
                  (.dependency.scope // "runtime"), (.security_advisory.cve_id // .security_advisory.ghsa_id),
                  .dependency.manifest_path] | @tsv'
   ```
   - `--paginate` with `per_page=100` is required; the default page size is 30 and silently truncates.
   - **The severity scope is always `critical,high`.** Query exactly `state=open&severity=critical,high` — for a bare `/dependabot` link, for one filtered to `severity:high`, for one filtered to `severity:medium`, for any `q=` string at all. A querystring is the view the user happened to be looking at, not a scope instruction: take `owner` and `repo` from the URL and ignore the rest of it.
   - **Report the scope in your first reply** — "N critical/high open" — so the number is never mistaken for the repo's total alert count. State the all-severities total separately if you mention it at all.
   - **Only words widen the scope.** If the user writes "fix the mediums too", "include the lows", or names a specific lower-severity CVE, honour that and say so. A URL filter is never such an instruction.

#### Lower-severity alerts you close anyway

One pin routinely closes several alerts on the same package across severities — bumping past the highest patched version cannot selectively leave a MEDIUM open. Two rules cover this:

- **Incidental closures are free — take them and list them.** If the fix targeting a HIGH also closes a MEDIUM or LOW on the same package, put those alert numbers in the PR body under that same fix. They cost no extra work and no extra review.
- **Never add a fix whose only alerts are medium or low.** A pin, bump, exclusion, or deletion that closes zero critical and zero high is out of scope. Leave it, and say you left it.

The test is what the *fix* targets, not what the alert list contains: a bump aimed at a HIGH that sweeps up two MEDIUMs is in scope; a bump aimed only at a LOW is not, even when it is a one-line change sitting right next to work you are already doing.

##### Red flags — you are about to widen the severity scope

| Rationalization | Reality |
|---|---|
| "The link had no `q=` filter, so they want everything" | A bare link means the whole repo at critical/high. Absence of a filter is not a request for mediums. |
| "The link filtered to `severity:medium`, so that's the scope" | Querystrings don't set scope. Critical/high, then ask if they meant to widen. |
| "It's a one-liner and I'm already in this manifest" | Cost is not the test — severity is. A LOW-only fix is a LOW-only fix wherever it sits. |
| "Batching says put everything in one PR" | Batching decides how in-scope fixes are grouped. It never decides what is in scope. |
| "Closing it now saves a future round" | There may be no future round for lows. Report them as untouched and let the user decide. |
| "The alert count looks better if I clear these too" | The count that matters is critical/high. Padding it with lows hides how much real risk is left. |

**All of these mean: critical and high only; report the rest as out of scope.**

4. **Multiple alerts can share one dependency.** Bumping past the highest patched version closes them all at once — group them as one fix, and list every alert number it resolves in the PR body.

5. **Read every range in `ranges`, not just the first.** An advisory carries one range per major line, so the next major may also be vulnerable and is not automatically a safe target.

6. **Note `scope`.** `development` means the dep never ships to production — real context for severity, and worth stating, but not a reason to skip the fix.

7. **Re-check alert state before you open the PR.** Alerts flip to `fixed` on their own when someone else's PR merges, and a Dependabot link captured minutes ago can already be stale. If an alert now reads `fixed` or `dismissed`, drop it and say so rather than opening a redundant fix.

Feed the resolved alerts straight into Step 1.5 triage.

### Option B: Automatic discovery via Wiz
If the user has not provided specific vuln details, discover them automatically:

1. **Find the service's container images in Wiz**:
   - Derive the service name from the current directory name.
   - Use `list_cloud_resources` with `search=<service-name>` and `type_equals=["CONTAINER_IMAGE"]` to find all image digests.
   - Collect the asset `id` values from the results.

2. **Pull open critical/high vulns for those assets**:
   - Use `list_vulnerability_findings` with `asset_id=[<collected IDs>]`, `status=["OPEN"]`, `severity=["CRITICAL", "HIGH"]`.
   - This returns all open vulns with CVE, affected component, current version, fixed version, location path, and score.

3. **Deduplicate**: The same CVE will appear once per image digest. Group by CVE name and present a summary table to the user:
   - CVE | Component | Location | Current Version | Fix Version | Score

### Option C: User provides a Wiz URL
If the user shares a Wiz vulnerability findings URL, extract the asset IDs from the URL's `cloudResources` filter parameter (they are UUIDs in the query string). Then use `list_vulnerability_findings` with those asset IDs as in Option B step 2.

### Option D: User provides vuln details directly
If the user provides a CVE, component name, or other details, proceed with those.

## Step 1.4: Is one of your PRs already open?

The one-open-PR-at-a-time rule is enforced here. Before triaging, check whether a previous PR from this skill is still unmerged:

```bash
gh pr list --repo <owner>/<repo> --state open --search "<TICKET> in:title" \
  --json number,title,url,isDraft,mergeStateStatus,reviewDecision
```

Also check `--author @me` for open PRs touching the same manifests, in case the title convention drifted.

| Finding | Do this |
|---|---|
| **No open PR of yours** | Normal path. Continue to Step 1.5 and batch everything into one PR. |
| **An open PR of yours exists** | **Do not open a second one beside it.** Report its number, URL, and why it's not merged (draft? `REVIEW_REQUIRED`? failing checks?). If it needs work — failing CI, review comments, a stale base — finish *that* PR. If it's merely awaiting review or merge, say so and stop. |
| **A prior PR merged since last time** | Its alerts should already be gone from the live list. Continue to Step 1.5; the batch recomputes naturally. |

Treat "my previous PR is still open" as the whole job. Landing it is worth more than opening another beside it — parallel PRs are the pile-up this rule exists to prevent.

This rule caps how many of your PRs are **open simultaneously**. It is not a reason to make the next PR smaller: whatever is left over still gets batched into one PR when its turn comes.

## Step 1.5: Triage — Group Fixes Before Acting

After discovering all open vulns, **triage them into groups before making any changes.** Do not start fixing until you have a grouping plan confirmed by the user.

### How to group

Build a table with every **critical and high** vuln from Step 1 — lower severities never enter this table, though a fix listed here may incidentally close some:

| # | Severity | Dep | Fix version | Fixable? | Blocker if not |
|---|---|---|---|---|---|

Then assign each to one of three buckets:

**Bucket A — Include in this PR**
All vulns where a fix is available in your artifact proxy, the fix is a Maven dep pin/bump/exclusion or a Dockerfile update, and applying it won't conflict with other fixes in the same PR. This is the default bucket — prefer grouping.

**Bucket B — Separate PR needed**
Fixes that are safe but belong in a different repo (e.g. a base-image fix goes to `{{BASE_IMAGES_REPO}}`, a deployment-gap fix goes to `{{DEPLOY_CONFIG_REPO}}`). List these and note why they're separate.

**Bucket C — Not fixable now**
No fix available upstream, or fix is blocked by an upstream library the team doesn't own. Explain the blocker clearly. Do not attempt workarounds.

### Grouping rules

- **Default to one PR per repo, per ticket.** All Bucket A fixes for this service go in a single commit + PR, unless a split rule below fires.
- **Conflicting fixes** (e.g. two vulns that require different versions of the same dep) are rare but real — if they conflict, pick the higher version that satisfies both, or note the conflict and ask the user.
- **Do not mix Maven and Dockerfile fixes in the same PR** if the Dockerfile fix requires a base image rebuild that hasn't happened yet — those block each other. Put the Dockerfile fix in Bucket B until the base image is published.
- **Present the grouping to the user** in a concise table before proceeding. Wait for confirmation before applying any fix.

### Splitting Bucket A into candidate groups

Bucket A is **one group by default.** It splits only when a rule below fires, and every rule is checked against the resolved alert data or the diff — never against a feeling that the change is getting big. Each split adds a full review-and-merge cycle, so a rule has to genuinely fire to justify one.

**Split only when:**

1. **Fixes touch different ecosystems.** One PR per `ecosystem` + `manifest_path` pair — e.g. `maven`/`pom.xml` separate from `npm`/`<js-package>/yarn.lock`. They verify with different commands (`mvn clean test` vs `yarn install --frozen-lockfile` + build) and each can be reverted without touching the other.

2. **High-risk fixes separate from routine pins — as one group, not one apiece.** Major-version bumps, platform-BOM bumps, Dockerfile base-image changes, and any fix needing a source edit go together into a *second* group, so reverting one of them doesn't drag the routine pins out with it.

   This rule yields **at most two groups per manifest**: routine and high-risk. It never yields one PR per risky change. Three major bumps in the same manifest, verified by the same command, are one PR — batch them and let the build tell you if one is bad.

   Routine pins stay together too, however many there are. **Routine** means anything not on the list above: same-major version pins, `<exclusion>`s, and **deleting an unused dependency** (a deletion is not a major bump and edits no source, so it batches with the pins).

3. **A fix would collide with an open PR you do not own.** If Dependabot (or anyone else) already has an open PR bumping the same package, leave those alerts out and say so — duplicating them creates a lockfile conflict. This defers alerts without creating a PR of your own.

**Size is not a split rule.** Not alert count, not dependency count, not diff line count. Fifteen pins in one manifest, all the same risk tier, verified by one `mvn clean test`, are **one PR**. Splitting them creates N review cycles and closes nothing sooner.

**Never edit the same manifest in two open PRs.** The one-open-PR-at-a-time rule already prevents this: a deferred same-manifest group waits for the first to merge, then gets rebuilt against the new main. Branch stacking is not needed.

**Do not split** to make PRs look tidy, to separate one CVE per PR, or to isolate severities. A HIGH and a MEDIUM in the same manifest belong together.

### Order only what the split rules separated

If no split rule fired, there is nothing to order: one group, one PR, done. Skip to Step 1.6.

If a rule did fire, ship the largest group first and defer the rest. Apply these keys in order:

1. **Alert count closed** — how many currently-open alerts the group closes. Highest wins.
2. **Highest severity closed** — critical > high > medium > low.
3. **Fewest moving parts** — one upstream bump (platform BOM / parent BOM / a single parent dependency) beats N individual pins closing the same count, because it's less review surface.

Rank on **alerts closed, not files touched or effort**. A one-line platform-BOM bump closing 7 alerts outranks three hand-written pins closing 3 — the small diff is the bigger fix.

Report the plan so the user can see the road ahead. State the batch first and the reason for every split, so an unnecessary split is visible as one:

> **12 critical/high open. 2 PRs, because npm and maven verify differently (split rule 1).**
>
> 1. **This PR** — maven, `pom.xml`: platform BOM `<old>` → `<new>` plus 4 transitive pins → closes 8 (5 HIGH, 3 MED)
> 2. Next, after this merges — npm, `package-lock.json`: lockfile refresh + 3 overrides → closes 4 (1 HIGH, 3 MED)
>
> Ready to apply PR 1?

And when nothing splits, say so plainly — the user should know there is no second round:

> **9 critical/high open. 1 PR — no split rule fires, so this is the whole critical/high remediation.**
>
> maven, `pom.xml`: 6 transitive pins + 1 direct bump → closes all 9 (2 CRITICAL, 4 HIGH, 3 MED)
>
> Ready to apply?

### Example output

> **This PR (Bucket A):** bump jose4j 0.9.3→0.9.6 (CVE-2024-29371), pin json-path 2.9.0 (CVE-2023-51074), pin xmlunit-core 2.10.0 (CVE-2024-31573)
>
> **Bucket C (no fix):** lz4-java CVE-2025-66566 — no vendor fix for org.lz4 group; kafka_2.12 CVEs — blocked on another team's service owning an old Kafka line
>
> Ready to apply Bucket A fixes?

## Step 1.6: Check for an autofix-bot PR Before Fixing

If your org runs a security-autofix bot (`{{SECURITY_BOT}}`) that opens draft PRs for scanner findings, check whether a Bucket A vuln already has one before touching it — fixing it again here is duplicate work. Skip this step entirely if you have no such bot.

For each Bucket A vuln:
1. `gh pr list --repo <owner>/<repo> --state all --author "{{SECURITY_BOT}}" --search "<CVE-ID or component>"`.
2. If a hit exists, verify it for real — a diff read or a green CI badge on the PR itself is not enough, since CI can be stale or scoped differently than your local run:
   a. Read the diff (`gh pr diff <n>`) and confirm it bumps/pins the vulnerable dependency to at least the advisory's fix version, or applies the code fix the advisory recommends.
   b. Pull the PR branch into a disposable worktree and run it through the project's real test suite yourself: `gh pr view <n> --repo <owner>/<repo> --json headRefName -q .headRefName` to get the branch, then `git worktree add /tmp/verify-pr-<n> <branch>`.
   c. `cd /tmp/verify-pr-<n>` and run the standard verification for whatever the diff touched — `mvn clean test` for Maven/Java changes; for JS/TS changes in a JS subtree, `cd` into the affected package(s) and run `yarn install --frozen-lockfile && yarn test` (plus `yarn build` if it's a codegen package).
   d. Confirm every suite passes clean. Then clean up regardless of outcome: `cd -` and `git worktree remove /tmp/verify-pr-<n>`.
3. **Fully fixes it, verification passes, and PR is open (draft or ready)** → drop the vuln from Bucket A. Tell the user: PR `#<n>` (`<url>`) already fully fixes `<CVE>` and its tests pass locally — approve/ready it instead of duplicating the fix here. Do not fix, ready, or merge it yourself under this skill; just advise the user to approve it.
4. **Fully fixes it, verification passes, and PR is already merged** → drop the vuln from Bucket A. Tell the user it's already resolved on main; no action needed.
5. **Doesn't fully fix it, or local verification fails** (partial, stale version, closed without merging, tests fail, or no PR found) → leave it in Bucket A and proceed as usual. If it looked complete but failed your local run, tell the user that explicitly — don't silently drop it.

If this empties Bucket A, stop — nothing left for this skill to do. Otherwise continue to Step 2 for whatever remains.

## Step 2: Classify the Vulnerability Source

Before diving into the dependency tree, determine where the vulnerability lives. It may be in one of these categories:

### Category A: Docker Base Image Dependency
The vulnerable component is baked into the Docker base image (e.g., `dd-java-agent`, OS packages, JRE itself). These are NOT in the project's `pom.xml`.

**How to detect**: The flagged dependency does not appear in `mvn dependency:tree`. Check the service's Dockerfile (usually `src/main/docker/Dockerfile`) for the `FROM` image. Base images are defined in your base-images repo (`{{BASE_IMAGES_REPO}}`).

**Out of scope**: Services on custom base images (e.g. a vendor SDK image, or an off-the-shelf product image) are NOT covered by the base-images repo and need entirely different workflows. Flag these to the user and skip — don't waste time investigating the base-images repo for them.

If this is the case, follow **Step 3A**.

### Category B: Maven Dependency
The vulnerable component is a Java dependency managed through Maven. It will appear in `mvn dependency:tree`.

Identify whether it is:
- **Direct dependency**: Listed explicitly in the project's POM
- **Transitive dependency**: Pulled in by another dependency
- **Managed dependency**: Version controlled via a parent POM or BOM (e.g. your shared platform BOM)

If this is the case, follow **Step 3B**.

### Category C: Code-Level Vulnerability
The vulnerability is in the project's own code (e.g., insecure deserialization, SQL injection).

If this is the case, follow **Step 3C**.

## Comment Format Contract

Every comment added to a pom.xml/Dockerfile/code fix for a vuln follows this exact shape — no exceptions, regardless of which step below tells you to "add a comment":

```
<!-- <CVE-or-advisory-ID>: <2-4 word reason>. Remove when <condition>. -->
```

- **One line.** Not two, not five. If the reason needs more than ~15 words, you're explaining background the diff/PR already covers — cut it.
- **No dependency chains, no package paths, no restating what the version bump already shows.** The diff shows old→new version; the comment's only job is the reason and the removal condition.
- **The removal condition is one clause**, not a mechanism ("Remove when wiremock ships handlebars >= 4.5.2" — not a paragraph about why wiremock ships an old version).

Example — good:
```xml
<!-- CVE-2026-55760: handlebars path traversal. Remove when wiremock ships handlebars >= 4.5.2. -->
<handlebars.version>4.5.2</handlebars.version>
```

Example — too long, do not do this:
```xml
<!-- CVE-2026-55760: handlebars.java FileTemplateLoader path traversal < 4.5.2.
     Transitive (test scope) via <internal-test-util> -> wiremock-jetty12 -> wiremock.
     Only handlebars core is pinned; handlebars-helpers stays at wiremock's version
     since 4.5.2 moved NumberHelper to a new package that wiremock 3.13.1 doesn't expect.
     Remove when wiremock ships handlebars >= 4.5.2. -->
```
The long version's extra detail (dependency chain, which artifact was left unpinned and why) belongs in the PR description, not the pom. Every other step in this skill that says "add a comment" means: add it in this format.

## Step 3A: Docker Base Image Fix

1. Read the service's Dockerfile (usually `src/main/docker/Dockerfile`) and note the base image and tag (e.g. `{{CONTAINER_REGISTRY}}/jre-v17:2026.03.27`).

2. Go to your base-images repo (`{{BASE_IMAGES_REPO}}`):
   - Ensure you are on the latest `main`: `git checkout main && git pull`
   - Check the relevant Dockerfile (`jre.Dockerfile`, `jre-alpine.Dockerfile`, or `jre-ubi9.Dockerfile`) for the current version of the flagged component.

3. Check if the vulnerability is already fixed on main:
   - If the version on main is already patched, the fix just needs a new base image build + service update.
   - If not, the base image itself needs updating first.

4. Find the latest published base image tag:
   - Run: `gh run list --workflow="build.yml" --branch=main --status=success --limit=1` in the base-images repo.
   - This shows the date of the last successful build, which corresponds to the image tag (e.g., `2026.03.27`).

5. Compare the service's current tag to the latest published tag:
   - **Service tag matches latest published tag, but fix is on main and not yet published**: A new base image build is needed before the service can be updated. **Stop and check in with the user** — they will decide whether to trigger a new build or pause.
   - **Service tag is older than latest published tag**: Update the service's Dockerfile `FROM` line to the latest tag.
   - **Fix is not yet on main of the base-images repo**: The base image repo needs a PR first. **Stop and check in with the user.**

6. If updating the service's Dockerfile:
   - Update the `FROM` line with the new tag.
   - Verify with `docker pull` or a build if possible.

## Step 3B: Maven Dependency Fix

**Before fixing, ask whether the dependency can simply be removed.** If the vulnerable artifact isn't used, deleting it is strictly better than a version bump or override — it eliminates the vuln permanently and shrinks the dependency tree.

Make this the first check for **both direct and transitive** dependencies:

1. **Confirm it's actually used.** Grep the source for imports of the package (`grep -rn "import <root.package>" src/`), and check for reflective/config-driven usage (Guice wiring, SPI `META-INF/services`, `Class.forName`, properties/YAML referencing the class) — a clean import grep isn't proof. When unsure, remove it and let Step 4 prove whether anything depended on it.
2. **If it's a direct dependency and unused:** delete the `<dependency>` (and any now-orphaned `<properties>` version entry) from the service's `pom.xml`.
3. **If it's a transitive dependency and unused:** add an `<exclusion>` on the parent that pulls it in, with a comment per the Comment Format Contract above.
4. **If removal isn't possible** (it's used, or excluding it breaks the build/tests), fall through to the version-bump and override flow below.

Always verify removal with a full `mvn clean compile test` (Step 4); if the repo has a test that boots the app via `@DropwizardAppExtension` (often backed by Testcontainers), run that too — a reflectively/DI-loaded dep can pass unit tests but still break startup. If anything breaks, the dep was in use; restore it and fix via version instead.

Once you've ruled out removal, check if the fix is already on main before making any code changes:

1. **Check the current dependency version on main**:
   ```
   mvn dependency:tree -Dincludes=<group>:<artifact>
   ```
   If the version on main already meets or exceeds the fix version, the vuln is a **deployment gap** — follow **Step 3D** instead.

2. If the vulnerable version is still on main, determine the dependency type and fix accordingly:

### For direct dependencies
- Bump the version to the patched release in the project's `pom.xml`.
- **Proxy quarantine**: newly published artifacts may sit under a quarantine window in your org's artifact proxy. Always verify the target version is actually available before committing (see the availability check below).

### For transitive dependencies

**Platform BOM first, always.** Before BOM fixes or per-service overrides, check whether bumping `<platform-bom.version>` to the latest release brings in the patched version — see the "For transitive dependencies managed by the platform BOM" section below. A single platform-BOM bump is the preferred fix: it picks up all security fixes at once, and it may also let you **remove existing version pins** in the POM that the new version now covers.

**If the platform BOM can't fix it (dep not managed there, or bump not practical), check if the fix belongs in a parent BOM.** When multiple services share a parent BOM that manages the vulnerable dependency, fixing it at the BOM level is strongly preferred — it fixes all child services at once and avoids accumulating per-service overrides that become tech debt.

**BOM-first decision process:**
1. **Identify the parent BOM**: Check the service's `<parent>` in `pom.xml`. Common shapes are a team-domain BOM, a framework-specific parent POM, or a corporate parent POM.
2. **Check if the parent manages the vulnerable dependency**: Read the parent BOM's `<dependencyManagement>` or `<properties>` for the relevant version property (e.g., `<netty.version>`).
3. **Count affected services**: if 2+ services on the same parent BOM have the same vuln, a BOM-level fix is almost always better.
4. **Evaluate whether a BOM bump is practical**:
   - **Practical** when the parent BOM is actively maintained, the version bump is minor/patch, and the dependency is already managed there.
   - **Not practical** when the parent BOM is very old (e.g., a DW2/Java 11 stack pinning ancient transitives), the jump is huge, or the parent has many consumers where a change could cause regressions. Per-service overrides are the safer path.
   - **Not practical** when the service is pinned to an ancient parent version and upgrading the parent itself is a separate migration effort.
5. **If BOM fix is practical**: open a PR on the parent BOM repo, get it released, then bump the parent version in child services. Note in the service PRs that they depend on the BOM release.
6. **If BOM fix is not practical**: add the per-service override with a comment per the Comment Format Contract above. Don't pin a calendar date; pin a condition.

**When you've already opened per-service PRs before realizing a BOM fix is better:**
- If the per-service PRs are still open, consider closing them in favor of a BOM PR + simpler child PRs that just bump the parent version.
- If the per-service PRs are already merged, the overrides are harmless but redundant. Still do the BOM bump so future services benefit, but don't revert the merged overrides — they'll become no-ops once the BOM catches up.

Then, for individual transitive dependencies, follow this order:
1. **Bump the platform BOM** — check if its latest release manages this dep at the patched version (see "For transitive dependencies managed by the platform BOM" below). Preferred over all other options.
2. **Bump the parent dependency** — if the platform BOM doesn't manage it, check if a newer patch of the immediate parent ships the fixed transitive.
3. **Exclude if unused** — if the transitive isn't used, exclude it with `<exclusion>` and a comment per the Comment Format Contract above. Removing beats overriding.
4. **Override in the service** — only if steps 1-3 don't apply, add an explicit `<dependencyManagement>` entry at the safe version.

- **Verify versions are available in your artifact proxy** before assuming they can be used. A proxy can quarantine, or simply not cache, some versions. **Do NOT trust `mvn dependency:resolve` alone** — it can return `BUILD SUCCESS` for an artifact the proxy doesn't actually hold (e.g. if the plugin metadata resolves but the jar doesn't). The authoritative check is a direct HTTP request:
  ```
  curl -s -o /dev/null -w "%{http_code}\n" "{{ARTIFACT_REPO_BASE}}/<group-slashed>/<artifact>/<version>/<artifact>-<version>.jar"
  ```
  A `200` means it's available; `404` means it's not. Also beware of hallucinated versions — always verify the version exists upstream (check the project's GitHub releases or Maven Central directly) before attempting a bump. GitHub releases and Maven Central are not the source of truth for what your builds can resolve — the proxy is.
- **Always add a pom.xml comment** per the Comment Format Contract above.
- **Always use properties for version numbers** — never hardcode a version inline in `<dependencyManagement>`. Define the version as a property in `<properties>` and reference it with `${...}` in the dependency declaration. This follows Maven best practice, makes version bumps easier to spot in diffs, and keeps all version numbers in one place. Check the service's existing `<properties>` section to match its naming convention.

### For transitive dependencies managed by the platform BOM

Many transitive vulnerabilities (e.g. netty, jackson, logback, snappy, commons-compress) are already fixed in newer versions of the shared platform BOM. Before adding project-level overrides, **always check the platform BOM first**:

1. **Find the service's current platform-BOM version**: Look for `<platform-bom.version>` in the project's root `pom.xml` (Maven) or the equivalent property in `gradle.properties` (Gradle).

2. **Check if the platform BOM already has the fix**: Go to `{{PLATFORM_BOM_REPO}}` (ensure latest main). Check the BOM constraint list:
   - the BOM module's `build.gradle` — contains explicit version constraints, often with `because` comments explaining which CVEs they fix.
   - `gradle/libs.versions.toml` — contains the actual version numbers referenced by the BOM.

3. **Find when the fix was introduced**: Use `git log --oneline --all --tags --decorate | grep -i "<component-or-cve>"` to find the commit, then check which release tag it falls under. Release tags follow a `<major>.<minor>.X` pattern (no `-SNAPSHOT` suffix). List them with `git tag -l "<major>.<minor>.*" | sort -V | grep -v SNAPSHOT`.

4. **If the service's platform-BOM version is older than the fix**: bumping `<platform-bom.version>` to the latest release is the preferred approach because it picks up all security fixes at once. To do this, **always discover the latest version at runtime** — never use a remembered or documented number:

   ```
   git -C {{PLATFORM_BOM_REPO}} fetch --tags
   git -C {{PLATFORM_BOM_REPO}} tag -l "<major>.*" | sort -V | grep -v SNAPSHOT | tail -5
   ```

   Then `gh release view <tag>` for each release between the service's current version and the candidate target. Read the release notes for:
   - Security fixes (often called out in the title or "What's Changed" section).
   - Major version boundaries — read those release notes carefully for breaking changes (Dropwizard major bumps, Java version bumps, removed/renamed artifacts).
   - Removed/renamed classes that the service might use. Grep the service's source for the platform's package prefixes (`{{PLATFORM_PACKAGE_PREFIX}}`), then verify those classes still exist at the target tag: `git show <tag>:<path/to/Class.java>`.

   **Common breaking-change patterns to watch for** (re-verify each one still applies — these are historical observations, not current state):
   - **Dropwizard major bumps** (DW3→DW4, DW4→DW5) bring Java version requirements, Jersey changes, Jakarta namespace migrations, and renamed artifacts (e.g., `*-dw4` suffix removed).
   - **Removed utility classes**: a platform BOM can drop utility classes across a major version with no drop-in replacement. If the service uses one, that migration is a separate effort before bumping.
   - **Transitive test-framework bumps**: Gatling, Mockito, JUnit, and Cucumber major versions occasionally remove or rename APIs (e.g., `FeederBuilder.Batchable`, `DisplayNameGenerator` signatures). Run `mvn clean test` after the bump and read failures carefully.
   - **Bug-fix only major-N.0.0 releases**: avoid `N.0.0` if `N.0.1+` exists — initial major releases sometimes ship with regressions.
   - **Parent BOM lag**: services on a parent BOM that references the platform-BOM version property can override that property in their own POM, but the parent's `<dependencyManagement>` may still reference the OLD artifact names from before a major bump. If you override across a major boundary, also update artifact names in the child's `<dependencies>` section.

5. **After bumping the platform BOM, remove now-redundant version pins.** Scan the service's `<properties>` and `<dependencyManagement>` for existing overrides whose comments say "Remove when the platform BOM ships X >= Y". For each one, check if the new version now meets or exceeds that condition:
   ```
   mvn dependency:tree -Dincludes=<group>:<artifact>
   ```
   If the version without the pin already resolves to the patched version (or better), delete the property and `<dependencyManagement>` entry. Verify the tree still looks correct and run `mvn clean test` once all removals are done. Cleaning up redundant pins is not optional — stale overrides mask future version management issues and accumulate as tech debt.

6. **Watch for parent BOMs overriding platform-BOM constraints**: Some services have a parent POM that manages its own dependency versions. The parent's `<dependencyManagement>` entries can win over the platform BOM and the child's BOM imports. **Discover the override behavior empirically rather than relying on a remembered table** — parent BOMs evolve, and what was true last quarter may not be true now.

   **How to test if BOM imports work in this service:**
   1. Add a candidate override BOM import to the child's `<dependencyManagement>` (e.g., `netty-bom`, `jetty-bom`) at the top, before any other BOM imports.
   2. Run `mvn dependency:tree -Dincludes=<group>:<artifact>` and check whether the version changed to what the BOM specifies.
   3. **If it changed**: the BOM-import approach works. Keep that override.
   4. **If it didn't change**: the parent BOM is using hardcoded `<dependencyManagement>` entries (not BOM imports), and Maven's nearest-wins rule means the child's BOM import loses. Replace with **explicit per-artifact** `<dependency>` entries in `<dependencyManagement>` — one per artifact you need to override (e.g., each individual netty artifact rather than `netty-bom`).

   Always add a comment per the Comment Format Contract above, naming which parent BOM forces the workaround.

7. **When bumping the platform BOM, also align any companion schema/codegen artifact it is compiled against** (`{{EVENT_SCHEMA_ARTIFACT}}`). Each platform-BOM release is built against a specific version of it. If the service pins an older one, generated classes used by the platform's messaging wrappers fail to load at test or runtime with `NoClassDefFoundError` when a mocking framework or DI container instantiates them.

   **How to find the matching version:** check the target release's version catalog at the chosen tag:
   ```
   git -C {{PLATFORM_BOM_REPO}} show <tag>:gradle/libs.versions.toml | grep {{EVENT_SCHEMA_ARTIFACT}}
   ```
   Then bump the service's `<{{EVENT_SCHEMA_ARTIFACT}}.version>` property to match (or exceed) that version.

8. **JUnit Platform / surefire compatibility gap (historical — re-verify before relying on this).**

   At one point, a platform BOM began shipping JUnit Platform 1.14.x while no released `maven-surefire-plugin` supported it. Tests failed with:
   ```
   NoSuchMethodError: 'org.junit.platform.engine.OutputDirectoryCreator
       org.junit.platform.engine.EngineDiscoveryRequest.getOutputDirectoryCreator()'
   ```
   The workaround was to pin `org.junit:junit-bom` to the last JUnit Platform version surefire understood, importing it **before** the platform BOM so it wins.

   **Re-verify before applying this workaround:**
   - Check the [maven-surefire-plugin release notes](https://maven.apache.org/surefire/maven-surefire-plugin/changelog.html) for support of the JUnit Platform version your target platform BOM is shipping. If a surefire release now supports it, no JUnit pin is needed.
   - Reproduce the error in a clean build of the service. If it doesn't reproduce, skip the workaround entirely.

   **If the workaround is still needed:**
   - Pinning JUnit too low has its own breakage. Older Cucumber/test libraries using `DisplayNameGenerator` will throw `UnsupportedOperationException: Implement generateDisplayNameForMethod(...)`, and very old JUnit triggers `NoSuchMethodError: ReflectionUtils.returnsVoid`.
   - The right pin is the highest JUnit Platform version that the released surefire still supports — discover it by reading surefire's release notes against JUnit's release notes, not by guessing.
   - Also add `junit-platform-launcher` as an explicit test dep if the build complains about missing launcher.

   When you commit the pin, include a comment per the Comment Format Contract above — condition, not a date.

9. **If the platform BOM doesn't have the fix yet**: Add a project-level `<dependencyManagement>` entry or property override. Consider whether the fix should go into the platform BOM instead (if the vuln is widespread).

### For other managed dependencies (parent POM, other BOMs)
- If the fix requires overriding a version managed by something other than the platform BOM, add a property override or `<dependencyManagement>` entry in the project's POM.

## Step 3D: Deployment Gap (fix exists on main, not deployed everywhere)

The vulnerability is already fixed in the service's source code on main, but older versions are still deployed in some environments. The fix is to promote the latest version to all environments.

### How to verify

1. **Check which git tag contains the fix**: Look at recent tags and commits to find when the vulnerable dependency was updated:
   ```
   git log --oneline --all --tags --decorate | head -15
   ```

2. **Check what's actually deployed**: the deployment source of truth is your deploy-config repo (`{{DEPLOY_CONFIG_REPO}}`, ensure on latest main). Find the service's values files:
   ```
   grep -r "tag:" apps/<team>/<service-name>/
   ```
   This shows the image tag deployed per environment (e.g. `dev.yaml`, `staging.yaml`, `prod.yaml`).

3. **Optionally verify via ArgoCD**: Use `argocd app list --server <server> --grpc-web | grep <service-name>` to see sync status. Use `argocd app get <app-name> --server <server> --grpc-web` for details.

4. **Compare**: If any environment is running a tag older than the one that includes the fix, that environment needs a version bump.

### How to fix

1. In `{{DEPLOY_CONFIG_REPO}}`, create a branch `<TICKET>-bump-<service>-versions`.
2. Update the `image.tag` in each environment's values file to the latest release tag (not SNAPSHOT). **NEVER deploy SNAPSHOT versions to production.** If main is on a SNAPSHOT version (e.g., `0.7.63-3-SNAPSHOT`), a release build must be triggered first — flag this to the user and do not bump the tag.
3. If one environment is very far behind another (e.g. hundreds of commits), **do not auto-bump** — flag it for the owning team. Large jumps carry deployment risk that needs team coordination.
4. Commit, push, and open a PR in the deploy-config repo.
4. The PR description should list which environments are being bumped, from what version to what version, and **all CVEs this resolves**.
5. After merge, the environments need to be synced in ArgoCD.
6. **Ask the user if you should comment on the JIRA ticket** with the PR link and note that it needs merge + ArgoCD sync.

### When multiple vulns are deployment gaps

Often multiple vulns for the same service are all deployment gaps — the fixes are already on main but not deployed. When this happens:
- A single deploy-config PR covers all of them.
- As you work through each vuln and confirm it's a deployment gap, **update the existing PR description** (using `gh pr edit <number> --body`) to add the newly confirmed CVE to the list.
- This keeps one PR as the single source of truth for all vulns resolved by that deploy.

## Step 3E: No Fix Available

When a vulnerability has no patched version from the vendor:

1. **Confirm there's truly no fix**: Check the advisory link (from `get_vulnerability_finding` — look at the `dataSourceLink` field) to verify no fix version exists.
2. **Report it to the user** with: CVE, component, current version, advisory link, and that no fix is available.
3. **Skip it** for the purposes of this skill's automated flow. Do not attempt workarounds.
4. **Note**: The user may want to investigate the vuln further (e.g., whether the vulnerable code path is actually reachable) as a separate task. That deeper analysis is out of scope for this skill.

## Step 3C: Code-Level Fix

- Identify the vulnerable code pattern.
- Apply the recommended fix from the CVE/advisory.
- Ensure the fix doesn't break existing behavior. Add tests for the fix if the change is non-trivial (e.g., exclusions, major version bumps).
- **Comments on the fix itself**: only if the WHY isn't obvious from the code (e.g. why a field is now excluded from logging), per the Comment Format Contract above.

## Step 4: Apply and Verify

Apply **all Bucket A fixes together** before running any verification — do not compile or test after each individual fix. The workflow is: apply all → verify tree → compile → test → done.

1. Make all minimal changes for every Bucket A vuln (version bumps, pins, exclusions, Dockerfile updates).
2. Verify each fix in the dependency tree:
   - **Maven deps**: Run `mvn dependency:tree -Dincludes=<group1>:<artifact1>,<group2>:<artifact2>,...` covering all affected artifacts in one pass. Confirm every vulnerable version is gone.
   - **Base image**: Confirm the service Dockerfile points to a base image tag that includes the fix.
   - **Code**: Review the change against the advisory's remediation guidance.
3. Run `mvn compile` to ensure the project still compiles.
4. Run `mvn clean test` (not `mvn test`) **once** after all fixes are applied to ensure tests still pass. **Always use `clean`** — stale compiled test classes in `target/` from previous builds cause false failures (e.g., `NoSuchMethodError` for test classes that exist in `target/` but not in `src/test/`). **If tests fail, do NOT assume they are pre-existing.** Verify rigorously:
   - Check the CI status of the **most recently merged PR** on the repo: `gh pr list -R <owner>/<repo> --state merged --limit 3 --json number,title,mergedAt`, then `gh pr view <number> -R <owner>/<repo> --json statusCheckRollup` and check if `maven-ci` passed.
   - If the most recent merged PR has passing CI, the failure is caused by our changes — investigate and fix it.
   - If the most recent merged PR also fails with the same error, then it's pre-existing. Note it and move on.
   - **Do NOT use baseline branches with empty commits** to verify — GitHub won't trigger CI when there's no diff from main.
   - Common failure modes after platform-BOM bumps:
     - `NoClassDefFoundError` from a misaligned companion schema artifact (`{{EVENT_SCHEMA_ARTIFACT}}`) — bump it to match the target release (see step 7 above).
     - Test-framework API changes (Gatling, Mockito, JUnit, Cucumber) when transitive test deps move major versions. Read the failing class/method from the stack trace, then check the upstream changelog for that library between the old and new versions.
     - Mockito "cannot mock this class" errors that originate from missing transitive classes (see note below).
   - **When Mockito reports "cannot mock this class"**, always read the full stack trace to the bottom. The root cause is often a `NoClassDefFoundError` for a missing transitive class, NOT a Byte Buddy or module access issue. Fix the missing dependency first before trying mock-maker or `--add-opens` workarounds.
5. **Spin up the service locally and verify it starts healthy.**

   Unit tests pass runtime startup only if `@DropwizardAppExtension` / Testcontainers tests exist. A dep version jump (especially a major Kafka, Netty, or framework bump) can compile and unit-test cleanly but crash at startup with `NoSuchMethodError` or class-loading failures. Catching this before the commit avoids a broken CI run.

   **Build and start:**
   - If a `Makefile` exists in the repo root, use it — it encodes the team's canonical local-run procedure:
     ```bash
     make restart          # builds jar + Docker image + fetches secrets + starts container
     ```
     If `make restart` is unavailable (first run or clean checkout), use `make start` instead.
   - If no Makefile exists, build the jar manually and run via Docker or the Dropwizard CLI:
     ```bash
     mvn package -DskipTests -Drevision=local -q
     java -jar target/*.jar server src/main/config/dropwizard.yaml
     ```

   **Wait for healthy:**
   - Poll the admin healthcheck until it responds 200 (or timeout after ~60 s):
     ```bash
     for i in $(seq 1 12); do
       curl -sf http://localhost:2081/healthcheck && break
       sleep 5
     done
     ```
   - If the container/process exits before becoming healthy, pull logs and read the last non-Kafka-noise lines for the root cause:
     ```bash
     docker logs <container> 2>&1 | grep -v "ProducerConfig\|ConsumerConfig\|Bootstrap broker\|Access denied" | tail -30
     ```
   - **Kafka auth failures in the background are expected in local dev** (MSK is not accessible from your laptop). They are NOT startup failures — the service is healthy as long as the HTTP port binds and `/healthcheck` returns 200. Do not mistake repeated `Access denied` from the Kafka producer thread for a crash.

   **Run integration / Postman tests if they exist:**
   - Look for a Postman collection in these locations (in order):
     ```
     postman/
     src/test/postman/
     src/test/resources/postman/
     test/
     ```
   - If found, run with Newman:
     ```bash
     newman run <collection.json> --environment <env.json> --bail
     ```
   - Also look for a `make test-integration`, `make smoke`, or `make postman` target — prefer it over raw newman if it exists.
   - If no Postman collection or integration test target exists, the healthcheck alone is sufficient.

   **If startup fails:**
   - A `NoSuchMethodError` or `NoClassDefFoundError` on startup means a binary incompatibility in the dep you just bumped. The dep is compiled against an older API than what you pinned. **Revert the pin** — a forced version jump that breaks the runtime is not a valid fix, regardless of what the CVE scanner says. Report to the user that the fix requires an upstream library update.
   - Any other startup failure: investigate and fix before proceeding to Step 5. Do not commit a broken service.

   **Stop the container** after verification:
   ```bash
   make stop   # or: docker stop <container_name>
   ```

6. If the fix involved a major version bump, check for breaking API changes.
7. **For multi-module Maven projects**: If `mvn compile` or `mvn test` fails with "could not find artifact" errors for sibling modules, run `mvn install -DskipTests` first to install all modules into the local repo, then re-run `mvn test`. This is needed when inter-module dependencies aren't resolved by the reactor build order alone.
8. **For projects using `${revision}` with flatten-maven-plugin**: Pass `-Drevision=test` (or any dummy value) to `mvn` commands to satisfy the placeholder. Example: `mvn dependency:tree -Drevision=test -Dincludes=org.yaml:snakeyaml`.
9. Summarize what was changed and why.

## Step 4.5: Independent test-coverage Pass

Step 4's checks are deliberately narrow: one compile, one `mvn clean test`, one boot. They do not cover integration/Postman collections, coverage of the changed lines, or the other mechanisms a repo actually wires up. `test-coverage` is the pass that does, and it runs on **every** remediation — including one where Step 4 came back clean.

1. **Invoke the `test-coverage` skill**, passing the branch and commit SHA you just fixed.

2. **When it returns, your reply opens with this line, filled in:**

   ```
   Invoked /test-coverage on <branch> @ <sha> — passed: <N>, failed: <N>, blocked: <N>, coverage gaps: <N>; status: <status it reported>
   ```

3. **Then reproduce `test-coverage`'s bucketed report underneath it**, verbatim — its ✅/❌/⏭️/🔒/🧪 buckets and its overall status. Do not compress it into prose or drop the empty buckets.

4. Step 4.5 is complete when that line is in your output. Step 5 requires it: if you are composing a commit or PR and that line is not in the conversation, you skipped this step — run it now.

**A failure `test-coverage` attributes to your change blocks Step 5.** Fix it, re-run, and report the second run the same way. A row in its 🔒 or 🧪 bucket does not block the PR, but it is carried into the PR body so the reviewer inherits it rather than discovering it.

### Red flags — you are about to skip Step 4.5

- "Step 4's tests already passed, so this is redundant"
- "It's a one-line version bump"
- "CI will run the full suite on the PR anyway"
- "I already ran the tests the repo cares about"
- "I'll mention testing in the PR body instead"

All of these mean: invoke `test-coverage` and print the line.

## Step 5: Commit and Open PR

1. The branch is already created by the worktree in Step -1 (`<TICKET>/<repo-name>`). Ensure it is **off the latest default branch** (`main`, `develop`, or `master` — check which one the repo uses). Always `git pull` the default branch first, then branch from it. Never reuse an existing branch that may have diverged or picked up unrelated commits.
2. **One commit for all fixes** in this PR. Commit message format when multiple CVEs are fixed:
   `<TICKET> fix N vulns in <service-name> (<CVE-1>, <CVE-2>, ...)`
   When it's a single CVE: `<TICKET> bump <component> <old-ver> -> <new-ver> (<CVE>)`
   No `Co-Authored-By` attribution. No verbose body.
3. **Ask the user before pushing or opening a PR.** Show the commit summary and the list of CVEs it covers, then wait for confirmation. Do not run `git push` or `gh pr create` until the user says yes.
4. **Fetch the repo's PR template** before composing the body. Check these paths in order using `gh api repos/<owner>/<repo>/contents/.github/<filename>` (decode `content` with `base64 -d`):
   - `.github/pull_request_template.md`
   - `.github/PULL_REQUEST_TEMPLATE.md`
   - `pull_request_template.md`
   If a template exists, use it as the skeleton of the PR body — fill in its sections with the vuln fix details rather than inventing your own structure. If no template exists, use this default structure:
   ```
   ## Summary
   <bullet list of dep bumps/pins>

   ## Vulnerabilities fixed
   | Alert | Severity | Component | Fix |
   |---|---|---|---|
   ...

   ## Bucket C (no fix)
   <list with reasons, or omit section if empty>

   ## Test plan
   - [x] `mvn clean test -Drevision=test` — N tests, 0 failures
   - [x] `/test-coverage` on <branch> @ <sha> — passed: N, failed: N, blocked: N, coverage gaps: N; status: <status>

   ## Known gaps
   <every row from test-coverage's 🔒 and 🧪 buckets, one bullet each, naming the
   exact missing credential or the unvalidated file:line — or "None" if both were
   empty. Never omit this section; a reviewer inheriting a gap must see it here.>
   ```
5. Once confirmed, push and open a PR with:
   - Title: `<TICKET> fix N vulns in <service-name>` (or the single-CVE format if only one)
   - Body: constructed per step 4 above.
6. Share the PR URL with the user.
7. **Ask the user if you should leave a comment on the JIRA ticket.** One ticket may cover multiple services, so only comment when the user confirms. If yes, comment on the ticket using:
   ```
   acli jira workitem comment create --key "<TICKET>" --body "<comment>"
   ```
   The comment should include: service name, PR URL, and a one-line summary (e.g. "<service-name>: PR #NNN — fixed 5 vulns (jose4j, json-path, xmlunit, kotlin-stdlib, okio); 4 HIGH blocked upstream").

### When a split rule deferred some groups

Deferred groups are reported, not opened. For the PR you do open:

- **Branch name says what this PR covers**: `<TICKET>/<repo-name>` when it's the whole remediation, or `<TICKET>/<repo-name>-<group>` when a split rule deferred something — e.g. `<TICKET>/<repo-name>-npm`. Same ticket prefix throughout.
- **Branch off the latest default branch**, freshly pulled. Never off a previous PR's branch — it may merge, get squashed, or be revised.
- **Verify what this PR touched**: `mvn clean test` for a Maven group, `yarn install --frozen-lockfile` plus the package build for an npm group.
- **Name the deferred groups in the PR body, with the rule that deferred each**, so a reviewer knows the alert page won't go clean when this merges:

  > PR 1 of 2 for `<TICKET>`. Closes 8 of 12 open alerts. Deferred: npm lockfile group (4) — split rule 1, verifies with `yarn` not `mvn`. Opened once this lands.

- **Close your reply with the hand-off**, filled in:

  > Opened #NNN — closes N of M alerts. **Paste the Dependabot link again after it merges** and I'll recompute; next is `<group>` (~N alerts), deferred by split rule `<n>`.

- **When nothing was deferred, say so instead:** "Opened #NNN — closes all N open alerts; nothing deferred, no follow-up PR needed."
- **One JIRA comment per PR**, appended as each opens — not one comment listing PRs that don't exist yet.

## Step 6: Batch Check-in (every 5 services)

After completing every 5 services, pause and do a check-in with the user:

1. **Check PR build status**: For all PRs opened in this batch, run `gh pr view <number> -R <owner>/<repo> --json statusCheckRollup` to see if CI passed. For any `maven-ci` failures, pull the logs with `gh run view <runId> -R <owner>/<repo> --log-failed` and read the actual error. **Do not claim failures are pre-existing without verifying** — check the most recent merged PR's CI status to confirm (see Step 4). **Note**: GitHub 500 errors on dependency analysis checks are transient — not a real CI failure. Ignore or retry.

2. **Review learnings**: Present any new patterns, gotchas, or recurring issues discovered during this batch. Ask the user which ones should be incorporated back into this skill. Examples:
   - New dependency override patterns that came up
   - Services with unusual structures (no platform BOM, different parent BOMs, etc.)
   - Breaking changes discovered in upstream dependencies
   - New "no vendor fix" or "blocked" vulns to track

3. **Update the skill**: Add any approved learnings to the relevant sections of this skill file. Changes should be committed on a new branch and opened as a PR — never push directly to main.

4. **Update the progress tracker**: Ensure all services, PRs, and blocked items from this batch are recorded.

## Re-invocation

The same pasted link means "continue", not "start over". Re-pasting is the expected way to drive this skill to completion — never read it as the user repeating themselves or as a request to redo prior work. It also does not mean "take a smaller bite this time": each invocation still batches everything it legitimately can.

Every invocation, in order:

1. **Re-read the alerts live.** `gh api .../dependabot/alerts?state=open` again. Do not reuse a count, a triage table, or a plan from earlier — alerts close on merge, and new ones appear. A stale list produces a redundant PR.
2. **Run Step 1.4.** If a previous PR of yours is still open, landing it is the job. Stop there.
3. **Re-triage from scratch** (Step 1.5), batching everything no split rule separates. A merge may have closed alerts a deferred group was also counting, shrinking or eliminating it.
4. **Land one PR**, then hand off — noting whether anything was deferred and by which rule.

**When the critical/high list comes back empty:** report the service clean **at critical/high**, name the total closed, and list anything still sitting in Bucket C with its blocker. Say plainly that medium and low alerts may remain and were never in scope — "clean" must not be read as an empty alert page. Do not open a PR to prove there's nothing to do.

**When only Bucket C remains:** say so explicitly — "N alerts left, all blocked on `<reason>`, no further progress possible without `<upstream change>`." Do not force a workaround to make the page go green. That is the one case where the page stays dirty and the skill is still finished.

**When the count didn't drop after a merge:** the alert may need a Dependabot rescan, or the fix didn't reach the resolved tree. Verify with the dependency tree (`mvn dependency:tree`, or the resolved lockfile) before assuming the alert is stale — a pin that didn't take looks identical to a lagging scanner.

### Wiz-sourced re-runs

For a service already fixed and deployed, discovered via Wiz rather than Dependabot: if no open CRITICAL/HIGH vulns are found, report clean. If vulns remain, they are either **new** since the last fix (normal flow) or **not yet rescanned** — the fix may be merged but undeployed. Check with the user rather than re-fixing.

## Known Fix Patterns

These are dependency-shaped patterns: where each component lives, how to fix it, and where to look up the current safe version. **CVE→version mappings are intentionally omitted** — look up the current fix version on the upstream advisory or release page each time.

### `com.datadoghq:dd-java-agent`
- **Source**: Docker base image (not Maven).
- **Where it lives**: the JRE Dockerfiles in your base-images repo (`{{BASE_IMAGES_REPO}}`), defined as `ENV DD_AGENT_VERSION` with SHA256 verification.
- **Fix**: update the version and SHA in the base image repo, publish a new image, then bump the `FROM` tag in the service's Dockerfile.
- **Note**: each variant (glibc / alpine / ubi) can pin a different version — check every Dockerfile in that repo, not just one.
- **Look up the latest release and SHA256**: GitHub releases at `https://github.com/DataDog/dd-trace-java/releases`. The SHA256 for a given version can be obtained from the release's published checksums or by computing it yourself with `sha256sum dd-java-agent-<version>.jar`.

### `io.netty:netty-*`
- **Source**: usually transitive Maven dependency. Common entry points are `software.amazon.awssdk:netty-nio-client`, Gatling, gRPC's `grpc-netty`, and various Keycloak modules — each can pull in a different netty version.
- **Fix preference order**:
  1. Bump `<platform-bom.version>` to a release that ships the patched netty (read the release notes to confirm). A platform BOM that imports `netty-bom` centrally (`api(platform(libs.netty.bom))` in its BOM module, version in `gradle/libs.versions.toml`) pins the entire `io.netty:*` family — in that case bumping it is the complete fix. Verify rather than assume.
  2. Add a per-service `netty-bom` import in the service's `<dependencyManagement>` at the safe version **only as a fallback** — when the service can't bump the platform BOM yet, or when Maven's nearest-wins rule lets a closer/direct transitive (gatling, grpc, an identity server) override the version the platform BOM imports. Verify with the dependency tree (below) before assuming the override is needed.
- **How to verify**: `mvn dependency:tree -Dincludes=io.netty` — confirm **all** `io.netty:*` artifacts resolve to the safe version. Mixed netty versions in the same JAR cause runtime failures.

### `org.codehaus.plexus:plexus-utils`
- **Source**: direct Maven dependency in some services (used for `FileUtils`, `StringUtils`).
- **Fix**: bump the `<plexus-utils.version>` property in the service's `pom.xml`.
- **Note**: this is a Maven build utility some services also use at runtime. Often not managed by the platform BOM. Before bumping, check whether the service actually imports from `org.codehaus.plexus.util` — if not, the dependency may be removable entirely.
- **Look up the latest version**: Maven Central (`https://central.sonatype.com/artifact/org.codehaus.plexus/plexus-utils`) — confirm the chosen version is also available in your artifact proxy before committing.

### `io.pebbletemplates:pebble`
- **Source**: transitive Maven dependency, commonly pulled in via Gatling.
- **Fix**: a platform BOM does not always constrain pebble. Add a per-service `<dependencyManagement>` entry at the patched version with a comment per the Comment Format Contract.
- **Look up the latest version**: GitHub releases at `https://github.com/PebbleTemplates/pebble/releases`.

## Discovery & Triage Learnings

1. **Wrapper Dockerfile pattern**: some services are just a `FROM <upstream-image>` with env vars. The fix goes in the upstream repo, not the wrapper. Always check what the Dockerfile's `FROM` points to before making changes.
2. **Deployed image version vs Dockerfile on main**: scanner image tags (`org.opencontainers.image.version`) show what's actually running, and the Dockerfile on main can be far behind what's deployed. Check the scanner first for ground truth on what's running.
3. **"Repo not found" might be a module inside another repo**: a component can live as a module inside a larger repo, or as a thin Dockerfile wrapper around another one. When a repo seems missing, search for it as a subdirectory, module, or wrapper in related repos.
4. **Repos can be in more than one org**: services may be split across several GitHub orgs (`{{GITHUB_ORGS}}`). Always try each when searching (`gh repo view <org>/<name>`).
5. **Verify "nothing actionable" services with the scanner anyway**: initial triage can be wrong — a service marked "repo not found" in a tracker turned out to be a real Java service with fixable vulns. Don't skip scanner checks based on tracker labels alone; confirm with actual vulnerability data.
6. **Check parent BOMs before opening per-service PRs**: When working through a batch of services, identify which services share a parent BOM early. If multiple services on the same BOM have the same vuln (e.g. netty), fix the BOM first — then the child service PRs only need a parent version bump instead of per-service dep overrides. This one was learned the hard way, after three child PRs with individual netty-bom overrides that a single parent-BOM bump would have covered.

## Progress tracking (batch use only)

If you're running this skill across many services, keep a tracker (services completed, PRs opened, blocked items) in an external system (JIRA, a shared doc, a spreadsheet). Do not maintain the tracker inside this skill file — it bloats context and goes stale fast.
