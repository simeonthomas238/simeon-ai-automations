# Org configuration

Copy this file to `~/.claude/org-config.md` and fill in your company's values. The skills read it when they
hit a `{{TOKEN}}`. Leave a line as `unset` if the concept doesn't exist at your org — the skills will skip the
step that needs it instead of guessing.

Keep the real values here, on your machine. This file is deliberately not committed with values filled in.

| Token | What it is | Example |
|---|---|---|
| `{{ARTIFACT_REPO_BASE}}` | Base URL of your Maven proxy, up to and including the repo path. The skill appends `<group-slashed>/<artifact>/<version>/<artifact>-<version>.jar` and checks for a `200`. | `https://artifacts.example.com/repository/maven-central` |
| `{{CONTAINER_REGISTRY}}` | Registry + namespace your service base images come from. | `registry.example.com/platform` |
| `{{GITHUB_ORGS}}` | Every GitHub org your services can live in, comma-separated. Used when a repo lookup misses. | `example-core, example-platform` |
| `{{PLATFORM_BOM_REPO}}` | Local checkout path of the shared platform BOM/parent whose bump usually fixes transitive CVEs. | `~/dev/example/platform-bom` |
| `{{PLATFORM_PACKAGE_PREFIX}}` | Java package prefix(es) of that platform, for grepping usages before a major bump. | `com.example.platform` |
| `{{EVENT_SCHEMA_ARTIFACT}}` | Companion generated-code artifact the platform BOM is compiled against and that must move with it. | `events-schema-protobuf` |
| `{{BASE_IMAGES_REPO}}` | Local checkout path of the repo that builds your JRE/base images. | `~/dev/example/base-images` |
| `{{DEPLOY_CONFIG_REPO}}` | Local checkout path of the GitOps repo holding per-environment image tags. | `~/dev/example/deploy-config` |
| `{{ARGOCD_SERVERS}}` | ArgoCD server hostname(s), one per partition. | `argocd.example.com` |
| `{{VULN_EPIC}}` | Jira epic key that parents one vuln ticket per service. `unset` if you don't run one. | `SEC-1000` |
| `{{SECURITY_BOT}}` | GitHub login of a bot that opens autofix draft PRs, so the skill doesn't duplicate its work. `unset` if none. | `security-autofix[bot]` |
| `{{VAULT_ADDR}}` | Secret-store address used by `test-coverage` when a suite needs local secrets. `unset` if you use AWS Secrets Manager / 1Password instead — the skill discovers the store per repo either way. | `https://vault.example.com/` |
| `{{VAULT_ENV}}` | Vault namespace/env name for local dev. | `platform-dev` |
| `{{VULN_SLACK_CHANNEL}}` | Slack channel ID your services' scheduled security scans post to. `team-vuln-cleanup` searches code for it to build the repo list. | `C0EXAMPLE01` |
| `{{SECURITY_SCAN_WORKFLOW}}` | Reusable GitHub Actions workflow those scans call. | `example-org/shared-actions/.github/workflows/security-scan.yaml@main` |
| `{{REPOS_ROOT}}` | Local directory holding one checkout per team repo. | `~/dev/example` |
| `{{BRANCH_PREFIX}}` | Prefix for fix branches, placed before the ticket key. Leave empty for none. | `yourname/` |

## Values

```
ARTIFACT_REPO_BASE     =
CONTAINER_REGISTRY     =
GITHUB_ORGS            =
PLATFORM_BOM_REPO      =
PLATFORM_PACKAGE_PREFIX=
EVENT_SCHEMA_ARTIFACT  =
BASE_IMAGES_REPO       =
DEPLOY_CONFIG_REPO     =
ARGOCD_SERVERS         =
VULN_EPIC              =
SECURITY_BOT           =
VAULT_ADDR             =
VAULT_ENV              =
VULN_SLACK_CHANNEL     =
SECURITY_SCAN_WORKFLOW =
REPOS_ROOT             =
BRANCH_PREFIX          =
```
