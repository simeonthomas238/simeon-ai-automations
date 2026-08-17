---
name: test-coverage
description: Use when asked to fully test-verify a specific change — "run test-coverage", "verify this PR/version won't break anything", "run all the tests and confirm dev/local scope works" — in any service repo. Also invoked as the final step of fix-vuln.
---

# Test Coverage

Deep-verify one specific target (a PR, a branch, or "latest main") by first discovering what testing mechanisms this repo actually has, then running all of them. Produces a pass/fail report plus a coverage-gap assessment — whether existing/new tests actually exercise the changed lines, not just whether the suite is green. It does not fix anything found broken or write the recommended tests; report back and stop.

**Never hardcode a list of paths or commands and assume they apply.** Every repo wires tests differently — discover this repo's actual setup before running anything.


## Org configuration

Anything company-specific in this skill is a `{{TOKEN}}`: `{{VAULT_ADDR}}` and `{{VAULT_ENV}}`.

Read `~/.claude/org-config.md` when you need one. If it doesn't exist or lacks the key, ask the user for that
single value, use it, and offer to append it — never guess a secret store address or path. Step 2's Glean
lookups assume an internal-search MCP; skip them if your org has none.

## Step 0: Resolve the target — do not guess

"Latest version" is ambiguous. Resolve it to an exact commit before doing anything else:

| User said | Resolve to |
|---|---|
| "latest version" / "latest main" / no target given | `git fetch origin && git rev-parse origin/main` — the exact SHA, not just the branch name |
| "PR #N" | `gh pr checkout N`; use `gh pr view N --json headRefName,baseRefName,statusCheckRollup` to also grab existing CI status — don't duplicate a check that already ran green, but always re-run tests yourself rather than trusting the badge (CI can be stale or scoped differently) |
| A branch name | `git fetch origin <branch> && git checkout <branch>` |

State the resolved SHA/PR back to the user before proceeding. If local `main` is behind `origin/main`, pull before testing — testing stale local state produces a false report.

## Step 1: Discover the testing scope

Build an inventory of every testing mechanism this repo actually has, from these sources — in this order, since later sources confirm/correct earlier guesses rather than replacing them:

1. **CI workflows** (`.github/workflows/*.yaml`, `.circleci/config.yml`, etc.) — the ground truth for what "passing" means to this team. Read every workflow that triggers on `pull_request` or `push`. Note the exact commands/goals they run, any coverage/quality-gate tool invoked (e.g. Sonar, JaCoCo threshold), and any workflow that's `workflow_dispatch`-only or `schedule`-only (load tests, nightly jobs) — those are real test mechanisms but not part of a per-change verification pass; inventory them, don't run them, and say why.
2. **Build manifests** — `pom.xml` (all modules, not just root: look for `maven-failsafe-plugin` → `*IT.java` integration tests, `jacoco-maven-plugin` → coverage reporting, module names implying test-only purpose e.g. `*-big-tests`, `*-load-tests`), `build.gradle`, `package.json` scripts (`test`, `test:integration`, `test:e2e`).
3. **Makefile targets** — `grep -E "^[a-zA-Z_-]+:" Makefile` for anything test/verify/smoke/integration-shaped. A Makefile target is the team's canonical invocation — prefer it over reconstructing the equivalent command yourself.
4. **File-pattern scan** for test artifacts the above missed: `find . -iname "*.postman_collection.json" -o -iname "*.hurl" -o -iname "*IT.java" -o -iname "*Simulation.java" -o -ipath "*cypress*" -o -ipath "*playwright*"`. Also check for a contract/OpenAPI spec (`contract/*.yaml`, `openapi*.json`) — not runnable itself, but defines the request/response shape for Step 4's manual exercise pass.

Present the inventory to yourself (and, if it's non-trivial or surprising, to the user) as a table: **mechanism → how it's invoked → scope (unit / integration / load / contract) → runnable now locally or not**. "Not runnable now" covers things like load tests hitting a live deployed URL, or a suite needing a secret you don't have — name the blocker, don't silently drop the row.

## Step 2: Execute what Step 1 found

Run every discovered mechanism using **its own discovered invocation** — the Makefile target, the CI workflow's exact command, or the `package.json` script — not a generic guess:

- **Unit + integration tests bound to the normal build lifecycle** (e.g. Maven `test`/`verify`, a `make test`, `npm test`): run these always. Use `clean` first if the build tool supports it — stale build artifacts cause false passes/failures. If the CI workflow passes extra flags (a revision property, a profile, `-DskipITs` toggled differently on PR vs. snapshot workflows), mirror what actually runs on merge, not a simplified version.
- **Integration tests requiring local infra** (Testcontainers, a `docker-compose.yaml`): confirm Docker/compose is up before running; a `Could not find a valid Docker environment` failure means infra isn't running, not a code regression — start it and retry once before treating it as real.
- **Collection-based API tests** (Postman/Newman, Hurl, etc.) found in Step 1: run with the tool's runner (`newman run <collection> --environment <env> --bail`). If Step 1 found none, say so explicitly — "no Postman/API-collection tests in this repo" — then fall back to Step 4's manual exercise using whatever contract spec Step 1 found.
- **Load/performance tests** (Gatling, k6, etc.) that Step 1 flagged as hitting a live URL or needing dispatch-only secrets: do not run automatically. Report their existence and ask the user before triggering — these affect a shared environment, not just your local checkout.
- **If a mechanism fails, verify it's not pre-existing** before reporting it as caused by this change: check the most recently merged PR's CI status (`gh pr list --state merged --limit 3 --json number,statusCheckRollup`). If the same failure exists on a clean, unrelated main build, it's pre-existing — note it, don't block on it.

### Missing tool, missing knowledge, missing credential — resolve what you can, report only what's left

A required runner not being installed is **not** a blocker — install it, then run the mechanism:

| Missing | Resolve with |
|---|---|
| `newman` | `npx --yes newman run <collection> ...` — no global install needed |
| Any `npm`/`npx`-shipped CLI | `npx --yes <tool> ...` |
| A Python-based runner | `pip install --user <tool>` or `pipx run <tool>` |
| A Homebrew-available CLI (macOS) | `brew install <tool>` |
| A language runtime itself (e.g. no `java`, no `node`) | Check for an `.sdkmanrc`/`.nvmrc`/`.tool-versions` and install the pinned version; if no version manager is available and installing a runtime is genuinely heavyweight, report as a blocker |

Only report a missing tool as an unresolved blocker if installing it fails, requires `sudo`/system-wide changes you shouldn't make unprompted, or needs registry credentials you don't have.

**Missing credentials/secrets are different, but "different" does not mean "stop immediately."** Work the two tiers below before any 🔒 row is allowed to exist.

**Still forbidden, always:** inventing or guessing a secret value or secret path, printing a secret value into the transcript, committing a secret, disabling auth to make a mechanism pass, borrowing a colleague's token, or authenticating to a **production** environment to make a test go green.

**Tier 2 — missing knowledge.** You don't know a var name, service URL, secret path, port, Postman env, or *which secret store this repo uses*. That is documented company knowledge, not a credential. Search Glean (below) before reporting anything.

**Tier 3 — missing credential.** You know what you need but hold no valid token. Run the sanctioned self-service auth flow (below) and retry the mechanism once. Report 🔒 only if that flow itself fails.

#### Find what you're missing in Glean — required before writing any 🔒 row

If your org has an internal-search MCP (Glean or equivalent) indexing Confluence/Slack/Jira, query it with short keywords, not sentences. Skip this sub-step if you have none — the repo-side cross-checks below still apply:

- `<repo-name> local setup vault secret path` · `<repo-name> env vars` · `<service> postman environment`
- **Never assume the secret store.** Repos differ and actively migrate between Vault, AWS Secrets Manager, and 1Password — confirm which one backs *this* repo before authenticating, or you'll burn a login on the wrong system.
- Cross-check Glean against the repo itself: `.env.example`, `*.ctmpl`, `docker-compose.yml`, Dockerfile build args, and the repo's own onboarding skill if it has one.

#### Vault (if that's your store): authenticate non-interactively, then retry

```bash
export VAULT_ADDR="{{VAULT_ADDR}}"                     # from ~/.claude/org-config.md
export VAULT_ENV="{{VAULT_ENV}}"                       # confirm per environment
VAULT_OKTA_USER="$(git config user.email)"            # or the address Glean documents
PW=$(security find-generic-password -a "$VAULT_OKTA_USER" -s claude-vault-okta -w)
printf '%s' "$PW" | vault login -address "$VAULT_ADDR" \
  -method=okta username="$VAULT_OKTA_USER" password=-
cp ~/.vault-token ~/.vaultToken                        # some services read this path
```

- **The password lives in the macOS keychain — never in this file, never inline in a command.** One-time setup, run by the user: `security add-generic-password -U -a "<email>" -s claude-vault-okta -w`
- Keychain entry absent → that *is* a legitimate 🔒 row: ask the user to run the setup line above. Do not prompt for the password in chat.
- **Two different 403s, two different meanings.** `vault token lookup` → 403 means the token is *expired*: re-run the login. A 403 naming a path (`preflight capability check ... path "x/y/"`) means your policy genuinely lacks that path — re-logging in will not help; either the path is wrong (back to Glean) or you need access granted (a real 🔒 row).
- Write retrieved secrets straight into the gitignored file the repo expects (e.g. `clients.json` from its `.ctmpl`). Never echo values.
- Other environments differ only by `VAULT_ADDR`. Dev is the default; prod is off-limits for this purpose.

Report per mechanism: what ran, pass/fail counts or output, and anything skipped with the reason — and for skipped items, whether the reason is a tool you couldn't install, knowledge Glean didn't have, or a credential whose acquisition flow failed.

## Step 3: Assess whether coverage validates this change

Passing tests prove the suite is green, not that it exercises the diff. Check whether the changed lines are actually validated:

1. **Get the diff scope**: `git diff <merge-base>...<target> --stat` and the full diff for changed files/methods/branches.
2. **Map each changed hunk to a test that exercises it**:
   - If a coverage tool surfaced in Step 1 (JaCoCo, Istanbul/nyc, `go test -cover`, etc.), run it and check line/branch coverage **for the changed lines specifically** — not repo-wide %. Most tools support a diff-coverage mode or you can cross-reference the coverage report's line numbers against the diff.
   - No coverage tool: grep test files for the changed class/method/function names; read the matching tests to confirm they actually invoke the new/changed branch (a test that calls the method but never reaches the new `if` branch doesn't validate it).
3. **Classify each changed file/hunk**: covered (an existing or newly-added test exercises the new behavior), partially covered (happy path only, new edge case/branch untested), or uncovered (no test touches the changed lines at all).
4. **Uncovered or partially-covered hunks get a concrete recommendation** — name the changed method/branch and the specific scenario a new test should cover (e.g. "add a case for `parseAmount()` with a null input — the new null-check branch in `Foo.java:42` isn't exercised by any test"). Don't write the test yourself; this step recommends, it doesn't implement.

## Step 4: Local/dev boot verification

Static analysis and unit tests don't catch startup-time failures (classpath conflicts, DI wiring, bad config binding). Boot the real thing:

1. **Prefer a discovered Makefile target** (`make restart`/`make start`/`make run`) — it's the team's canonical local-run recipe (builds artifact + fetches secrets + starts container/process).
2. **No Makefile target** — build and run directly using whatever this repo's build tool produces (e.g. `mvn package -DskipTests` then `java -jar target/*.jar server <config>`, or the language-appropriate equivalent). Check IDE run configs (`.run/*.xml`, `.vscode/launch.json`) or docs for the exact config path/entrypoint and required env vars — a missing required var with no default can crash startup (e.g. dependency-injection wiring), not compile.
3. **Bring up local dependencies first** if a `docker-compose.yaml`/`compose.yaml` exists — bring it up, confirm containers report healthy before starting the app.
4. **Poll the health endpoint** discovered from config/docs until it responds success, or timeout after ~60s.
5. **Ignore expected local-only noise** — e.g. a message-broker producer thread failing to reach a managed cluster that isn't reachable from a laptop. Not a failure as long as the service's own health endpoint returns success.
6. **Exercise the actual endpoint(s) the change touches** — using the contract spec or existing tests (from Step 1) for the expected request shape. A 4xx validation response for a garbage/empty payload is a pass (proves the app logic runs); a 5xx or connection-refused is not.
7. **If startup fails** with a binary-incompatibility-shaped error (e.g. `NoSuchMethodError`/`NoClassDefFoundError` in JVM services): this is a dependency-version mismatch, not a flaky test — report it as a real blocker, don't retry.
8. **Stop what you started** once verification is done, whether it passed or failed.

## Step 5: Report

Output this exact structure — a bucketed checklist, not prose. Every mechanism from the Step 1 inventory lands in exactly one bucket.

```
## Test Coverage — <resolved target>

### ✅ Passed
- [x] <mechanism> — <count/result>
...

### ❌ Failed (attributable to this change)
- [ ] <mechanism> — <error>, not seen on baseline main (checked <PR#>)
...

### ⏭️ Skipped — resolved and not applicable
- [x] <mechanism> — <reason, e.g. "load test, live-env dispatch-only, not part of per-change verification">
...

### 🔒 Blocked — credentials/access needed
- [ ] <mechanism> — needs: <exact missing credential/secret/access>; tried: <Glean query run + auth flow attempted and how it failed>
...

### 🧪 Coverage gaps — this change isn't validated
- [ ] <file:line/method> — <what's untested, e.g. "null-check branch in Foo.java:42 added, no test calls parseAmount(null)">
...

### Overall status: FULLY TESTED | PARTIALLY TESTED — blocked on credentials | PARTIALLY TESTED — coverage gaps
```

**Coverage-gap bucket is separate from pass/fail.** All existing tests can pass while this bucket is non-empty — that's the whole point of Step 3: green tests don't mean the new behavior is exercised. If this bucket has any row, overall status includes "coverage gaps" (combine with the credentials suffix if both apply). Leave it empty only when Step 3 found every changed hunk covered — then write "No coverage gaps — all changed lines are exercised by an existing or new test."

**Status rule, not a judgment call:** if the 🔒 bucket has any row, overall status includes **blocked on credentials**; if the 🧪 bucket has any row, it includes **coverage gaps**; either makes "fully tested" wrong (combine both suffixes if both buckets are non-empty). A missing tool that got installed and retried in Step 2 does not count against this status — only unresolved credential/access gaps and unvalidated hunks do. **Every 🔒 row must carry its `tried:` clause** naming the Glean query and the auth flow you attempted; a row without one means you skipped Step 2's tiers and the report isn't finished. Do not soften this (no "mostly tested," no "tested except for one minor thing") — the buckets themselves are the evidence, state the status mechanically from whether they're empty.

**Close every report with an explicit ask**, even if both the 🔒 and 🧪 buckets are empty (then say "Nothing needed — fully tested."):

```
### What I need from you
1. <exact credential/access/action, e.g. "Vault token for <env> with policy X, or run `vault login` and confirm this session's token has it">
2. <next one, if any>

### Recommended additional tests
1. <file:line/method> — <scenario a new test should cover, from the 🧪 bucket>
2. <next one, if any>
```

Each credential item names the specific credential, secret, or access — not "fix the auth issue." If you don't know the exact policy/secret name, say what error you got and who would know (e.g. "ask whoever owns Vault provisioning for this service"). Omit the "Recommended additional tests" section entirely when the 🧪 bucket is empty — don't pad it with speculative test ideas beyond what Step 3 found ungated.

Do not fix failures found here — that's a separate task. Report and stop.

## Common mistakes

- Assuming a fixed set of paths (e.g. always checking `postman/`) instead of discovering what this specific repo actually uses — different repos put collections, IT tests, and load-test modules in different places, and some have mechanisms a generic checklist would never guess (Gatling modules, Hurl files, a Sonar quality gate).
- Reading only the root build file and missing per-module test setups (a `*-big-tests`/`*-load-tests` module with its own lifecycle).
- Running a load/performance suite against a live shared environment without asking first, because it "showed up in the search."
- Testing "latest" without pinning the SHA — the target moves under you mid-investigation.
- Trusting a green CI badge on a PR without re-running locally — badges can be stale or scoped differently than what you need to verify.
- Mirroring only part of the CI command (e.g. running `mvn test` when CI actually runs `verify` with IT tests and a coverage gate).
- Mistaking expected local infra-auth noise (Kafka/MSK, etc.) for a startup failure.
- Leaving containers/processes running after the check completes.
- Reporting "newman not installed" (or any missing runner) as a blocker instead of installing it (`npx --yes newman ...`) and actually running the check.
- Treating a missing credential (Vault 403, expired token) as instantly terminal. A 403 on an existing token means *expired* — re-run the auth flow and retry. Only an auth flow that itself fails earns a 🔒 row.
- Writing a 🔒 row for something Glean documents (a var name, a service URL, a secret path, which secret store the repo uses). That's missing knowledge, not a missing credential — search first.
- Assuming Vault because a `.ctmpl` exists. Services migrate to AWS Secrets Manager or 1Password; confirm the current store for *this* repo via Glean before authenticating.
- Asking the user for a password in chat, or pasting one into a command. The keychain entry is the only supported path; if it's absent, that absence is the 🔒 row.
- Reporting "all tests passed" as equivalent to "this change is validated" — an existing green suite can be entirely blind to the actual diff (e.g. no test calls the new branch at all). Step 3 exists because pass/fail and coverage-of-the-change are different questions.
- Recommending vague test additions ("add more edge case tests") instead of naming the exact changed method/branch and scenario — this must be actionable enough that someone else could write the test from the recommendation alone.
