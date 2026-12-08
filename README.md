# simeon-ai-automations

Three Claude Code skills for Java service maintenance:

| Skill | What it does |
|---|---|
| **`fix-vuln`** | Remediates Dependabot / CVE / container-scanner findings in a Java service. Resolves alerts live from the GitHub API, triages them into fixable-now / other-repo / blocked, and lands **the fewest PRs that can exist** — batching every compatible fix into one verified diff instead of one PR per CVE. Handles Maven pins, exclusions, dependency removal, parent-BOM and platform-BOM bumps, Dockerfile base images, and deployment gaps. |
| **`test-coverage`** | Deep-verifies one target (PR, branch, or `origin/main`). Discovers every test mechanism the repo actually wires up — CI workflows, Makefile targets, failsafe ITs, Postman/Newman, Gatling, coverage gates — runs them with *their own* invocations, boots the service locally, then reports whether the tests actually exercise the changed lines. Reports; never fixes. |
| **`team-vuln-cleanup`** | Runs `fix-vuln` across every repo that posts to your team's vuln Slack channel. Builds the repo list from a code search for the channel ID, pulls alerts live, and groups shared CVEs so each repo gets the right fix shape: a platform-BOM bump, an override removal, or a per-repo pin. Dispatches one worktree subagent per repo, checks each diff and dependency tree itself, then pushes the verified branches and lists the PR links. |

`fix-vuln` invokes `test-coverage` as its own Step 4.5, and `team-vuln-cleanup` invokes `fix-vuln`, so install all three.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/simeonthomas238/simeon-ai-automations/main/install.sh | bash
```

Copies both skills into `~/.claude/skills/` and drops a config template at `~/.claude/org-config.md`. Any
existing skill of the same name is moved to `<name>.backup.<timestamp>` first — nothing is overwritten in
place. Re-run it any time to update.

Or as a plugin, if you'd rather keep it updatable from inside Claude Code:

```
/plugin marketplace add simeonthomas238/simeon-ai-automations
/plugin install vuln-remediation@simeon-ai-automations
```

Or just clone and copy — the skills are plain Markdown, no build step:

```bash
git clone https://github.com/simeonthomas238/simeon-ai-automations
cp -R simeon-ai-automations/plugins/vuln-remediation/skills/* ~/.claude/skills/
```

## Configure once

These skills came out of a specific stack, and everything company-specific was pulled out into `{{TOKEN}}`
placeholders — artifact proxy URL, container registry, GitHub orgs, platform-BOM repo, deploy-config repo,
Jira vuln epic, autofix-bot login, secret-store address, vuln Slack channel, local checkout root. Fill in what applies at
`~/.claude/org-config.md` (see [`org-config.example.md`](org-config.example.md) for what each one means).

Nothing is required up front. A token you leave blank gets asked for the first time it's needed; a concept
that doesn't exist at your org (no autofix bot, no vuln epic, no GitOps repo) makes the skill skip that step
and say it skipped it.

## Use

```
/fix-vuln https://github.com/<org>/<repo>/security/dependabot        # every open critical/high
/fix-vuln https://github.com/<org>/<repo>/security/dependabot/265    # one alert
/fix-vuln CVE-2025-12345
/test-coverage                                                       # latest origin/main
/test-coverage PR 412
/team-vuln-cleanup                                                   # every repo in the vuln channel
```

Re-pasting the same Dependabot link means "continue" — `fix-vuln` re-reads the alerts live, checks whether its
previous PR is still open (landing that one comes first), and re-triages from scratch each time.

## Prerequisites

`gh` (authenticated), `mvn`, and Docker for the local-boot step. Optional: `acli` for Jira ticket lookups and
comments, `argocd` for deployment-gap checks, a container-scanner MCP (Wiz or similar) for discovering vulns
you weren't handed, and an internal-search MCP (Glean or similar) for finding a repo's local-setup docs.
Each is only needed by the step that uses it; the skills tell you what's missing rather than failing silently.

## Notes

- Skills are prompts, not code. Read them before running — `fix-vuln` edits `pom.xml`s, commits, and opens
  PRs, and it asks before pushing. `team-vuln-cleanup` asks once for a go-ahead on its plan, then pushes each branch that passes its checks without asking again.
- `fix-vuln` never merges, closes PRs, or deletes branches, and it won't deploy a `SNAPSHOT` to production.
- The recommended `.claude/settings.local.json` allowlist is in the fix-vuln skill itself, under
  *Recommended Permissions*. It intentionally excludes `mvn deploy`, `git push --force`, `gh pr merge`,
  and `gh pr close`.
