# Red Team Agent Monitors

eng-tooling-agent has one Datadog dashboard, which also tracks the finding dismiss rate, and three monitors. All three monitors cover `env:dev` only; prod has no monitors yet.

## Dismiss rate

Track the share of triaged findings that reviewers dismiss in the **Finding review — dismiss rate (triaged only)** group of the [eng-tooling-agent dashboard](https://app.datadoghq.com/dashboard/5jt-p9r-eb5), between the Findings and Fixes groups. This number judges the Sonnet 5.5 switch (SP-5061) and the dismissal feedback in triage prompts (SP-5068).

| Widget | What it shows |
|---|---|
| Dismiss rate | `100 * dismiss / (approve + dismiss)` over the selected time range |
| Triaged findings reviewed | Total reviews; check it before trusting the rate on a small sample |
| Reviews by decision | Approves and dismisses over time |
| Weekly dismiss rate | One value per week |
| Dismiss rate % by model | Compares Sonnet 4.6 and Sonnet 5.5 after the switch |
| Dismiss rate % by category | Shows which finding categories reviewers dismiss most |

Source metric: `clearme.engtoolingagent.finding.review{from_status:triaged}`, tagged by `decision`, `model`, `category`, `severity` and `repo`. The group stays empty until a reviewer approves or dismisses a finding through `/admin/findings`.

## Dashboard

**[eng-tooling-agent — security scans & fixes](https://app.datadoghq.com/dashboard/5jt-p9r-eb5)** (`5jt-p9r-eb5`)

Switch environments with the `$env` variable (default `dev`).

| Section | What it shows | Source metrics |
|---|---|---|
| Summary (last 7 days) | Scans run, scan success rate, findings discovered, critical + high findings, fix PRs opened, jobs running now | `scan.run`, `audit.findings`, `fixvuln.outcome`, `jobs.active` |
| Scans | Scan runs by type and outcome; job executor saturation | `scan.run`, `jobs.active`, `jobs.inflight`, `jobs.queue_depth`, `jobs.pool_max` |
| Findings | Findings by severity and triage status | `audit.findings` |
| Finding review — dismiss rate (triaged only) | Dismiss rate, triaged findings reviewed, reviews by decision, weekly dismiss rate, dismiss rate by model and by category | `finding.review` (SP-5061) |
| Fixes | Fix-vuln outcomes by status | `fixvuln.outcome` |
| Cost & throughput | Token usage by type, Bedrock latency, Bedrock calls by outcome | `tokens.*`, `bedrock.request.*` |
| Logs | Job lifecycle; errors and warnings | `service:eng-tooling-agent` logs |

All metric names start with `clearme.engtoolingagent.`.

## Monitors

SP-5045 added these monitors. `datadog-monitor-iac` manages them, so change them in code, not in the Datadog UI. Each one notifies `#alerts-app-platform` and `#alerts-dev`.

| Monitor | Fires when | What to do |
|---|---|---|
| [Kill switch is on](https://app.datadoghq.com/monitors/333016083) (`333016083`) | Any run aborts with `reason:paused` in the last 15 minutes | If the pause is intentional, ignore it. Otherwise turn off the LaunchDarkly flag `eng-tooling-agent-paused` (CLEAR+ / Dev). |
| [Suspicious agent shell command](https://app.datadoghq.com/monitors/333016075) (`333016075`) | The agent runs a shell command that matches a `SuspiciousCommands` rule, in the last 5 minutes | Find the job from the "suspicious agent shell command" ERROR log. If the command looks like credential access or exfiltration, turn on `eng-tooling-agent-paused` first, then investigate the repo content that steered the agent. If it is a legitimate build step, tune `SuspiciousCommands`. |
| [Agent run over token budget](https://app.datadoghq.com/monitors/333016078) (`333016078`) | Any run aborts with `reason:budget_exceeded` in the last hour | Read the job's `turn=` logs. If the run looped, fix the cause. If the work was legitimately large, raise `BEDROCK_MAX_TOKENS_PER_RUN`. |

## Gaps

- Prod has no monitors. Add prod copies of all three.
- No monitor covers dismiss rate. Add one after the Sonnet 5.5 comparison sets a baseline.
