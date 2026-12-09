# SP-5058 resolution (draft)

## Comment for SP-5058

We should build proof first, then fix verification, then chains. Proof also gives us a quality number that doesn't depend on reviewers, which SP-5061 needs: no one has approved or dismissed a finding since early September, and 2,344 sit in TRIAGED.

### Answers

**Proof.** Yes, a unit test that fails on current code is enough, as long as Java reads the result and separates an assertion failure from everything else. A proof job uses the fix pipeline's tools, writes one test under `src/test`, and never pushes. Java then:

1. Rejects the run if the diff touches anything outside test paths.
2. Runs only that test: `mvn -q -B -DskipITs -Dtest=<Class> -Dsurefire.failIfNoSpecifiedTests=false test`.
3. Reads the surefire XML. A `<failure>` (assertion) makes the finding `PROVEN`. A pass, a compile error, or an `<error>` (exception, missing Docker, port conflict) makes it `UNPROVEN` with the reason.

Maven first, because `RepoBuildVerifier` already detects `pom.xml` and the fix skill targets Java. npm/yarn come later through `jest --json`. `UNPROVEN` doesn't mean false; the reviewer still decides.

**Fix verification.** Before the PR opens, Java runs the proof test on the base commit (must fail) and on the fix commit (must pass). That flip, plus a compiling build, should be the blocking gate. The full `mvn verify` should become advisory and move into the PR body. The current gate blocks fixes that reviewers went on to merge. 19 code-fix jobs ended `PR_OPEN_BUILD_FAILED` after the agent's targeted tests passed. In the 15 ivs-gateway and billing-gateway runs, the agent traced the failure to `IvsGatewayApplicationTest`, which needs Docker, or to "port 8080 already in use". 13 of the 19 PRs were merged anyway, 5 were closed, and myclearme#1386 is unchecked.

After merge, the finding needs to move to `RESOLVED`. Today nothing reads PR state back, so the database shows 0 `RESOLVED` despite 13 merged fixes. The remediation PR registry (#139) has the write path; the GitHub sync that calls it (AP-3361/3362) isn't built. Once it is, a merge should trigger Pass 2.5 on the finding at the new HEAD and mark it `RESOLVED` only if the verifier no longer confirms it.

**Chained attacks.** Pass 1 tells the model to ignore MEDIUM issues, and Pass 3 only links cross-file data flows to Pass 1 IDs. Neither pass asks whether separate findings combine. We should:

1. Have Pass 1 emit MEDIUM issues as chain candidates. Store them, but keep them out of the review queue.
2. Add a chain pass per repo after Pass 2.5. Its input is the confirmed HIGH/CRITICAL findings plus the MEDIUM candidates, capped at 40. It returns chains with member finding IDs, attack steps and a severity.
3. Have Java drop any chain with fewer than two members or with an ID it doesn't know. Each surviving chain becomes one finding with `pass=CHAIN` and goes through Pass 2.5 and proof like any other.

**Sandboxing.** Proof jobs run bash on repo test code, which is the same exposure as fix jobs. The accepted risk in SP-5063 and the boundary in SP-5065 cover it. Proof jobs never push, so the SP-5054 guard doesn't apply.

**Existing tools.** SP-5066 answered this: keep the homegrown scanner.

### Build stories

1. Prove findings with a failing test (M). Replaces the SP-5057 draft.
2. Gate fixes on the proof-test flip and backfill merged fixes (S–M). Replaces the SP-5056 draft. Post-merge re-check waits on AP-3362.
3. Chain findings into multi-step attacks (M). Replaces the SP-5055 draft.

---

## Story 1: Prove findings with a failing test before review

A finding reaches the review queue backed only by the model's judgment. We should attach a test that fails on current code because of the vulnerability, and let Java decide whether it proves anything. The proof rate also becomes the quality metric that doesn't depend on reviewers. Size: M.

### Changes

* Add a `finding-proof` job. It clones the repo, runs the agent with the fix pipeline's tools and a new `prove-finding.md` skill, and never commits or pushes.
* Java rejects the run if the diff touches anything outside `src/test/**`.
* Java runs the one test class: `mvn -q -B -DskipITs -Dtest=<Class> -Dsurefire.failIfNoSpecifiedTests=false test`, and reads `target/surefire-reports/*.xml`.
  * `<failure>` → `PROVEN`.
  * Pass, compile error, or `<error>` → `UNPROVEN`, with the reason stored.
  * No `pom.xml` → `UNSUPPORTED`.
* Store `proof_status`, `proof_reason` and the test source on `security_findings`. Show them in `GET /admin/findings/{id}`.
* Run proof for HIGH/CRITICAL findings that Pass 2.5 confirmed, before they enter TRIAGED. Backfill the existing TRIAGED HIGH/CRITICAL `LIKELY_REAL` findings with a per-run cap.
* Emit `clearme.engtoolingagent.finding.proof{status,category,model}` and add proof rate to dashboard 5jt-p9r-eb5.

### Acceptance Criteria

- [ ] A proof run that changes non-test files is rejected
- [ ] `PROVEN` is set only from a surefire `<failure>`, never from the agent's summary
- [ ] Compile errors and environment errors land `UNPROVEN` with a reason
- [ ] The dashboard shows weekly proof rate by category and model

---

## Story 2: Gate fixes on the proof-test flip and backfill merged fixes

`fix-code-finding.md` already asks for a test that fails without the fix, and the agent reports doing it, but Java never checks. Meanwhile the full-suite gate marks fixes as failed that reviewers then merge: 19 code-fix jobs ended `PR_OPEN_BUILD_FAILED`, and 13 of those PRs were merged. Size: S–M.

### Changes

* Before the PR opens, Java runs the proof test (from Story 1, or the agent's new regression test) on the base commit and on the fix commit. It must fail on base and pass on the fix, or the job ends `FIX_FAILED` with the reason.
* Make the targeted flip plus compilation the blocking gate. Keep the full `mvn verify` result, but move it into the PR body as advisory.
* One-off backfill: for findings with a `pr_url`, read the PR state from GitHub and move merged ones to `RESOLVED`.
* After merge (blocked by AP-3362): when the sync sees a merge, run Pass 2.5 on the finding at the new HEAD. Mark it `RESOLVED` only if the verifier no longer confirms it; otherwise reopen it to TRIAGED with a note.

### Acceptance Criteria

- [ ] No code-fix PR opens unless its test fails on base and passes on the fix
- [ ] A Docker-dependent test elsewhere in the suite no longer fails the gate
- [ ] The 13 merged fix PRs show `RESOLVED`
- [ ] After AP-3362, a merge triggers the Pass 2.5 re-check

---

## Story 3: Chain findings into multi-step attacks

Pass 1 ignores MEDIUM issues, and no pass asks whether findings combine. A MEDIUM info leak that exposes an ID plus an IDOR on that ID is a HIGH attack that we never report. Size: M.

### Changes

* Change `security-audit-pass1-scan.md` to emit MEDIUM issues tagged as chain candidates. Store them with status `CANDIDATE`; they never enter TRIAGED on their own.
* Add a chain pass after Pass 2.5. Input: the repo's confirmed HIGH/CRITICAL findings plus up to 40 MEDIUM candidates. Output: chains with `memberFindingIds`, ordered attack steps, entry point and severity.
* Java drops chains with fewer than two members or an unknown member ID.
* Each chain becomes one finding with `pass=CHAIN` and goes through Pass 2.5 and Story 1 proof.

### Acceptance Criteria

- [ ] MEDIUM candidates are stored and never shown in the review queue alone
- [ ] Every chain finding lists at least two real member findings and its attack steps
- [ ] Chain findings go through Pass 2.5 and proof
