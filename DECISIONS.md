---
title: "ai-design-system-demo-app: Decisions"
type: decision-log
date: 2026-07-13
updated: 2026-12-16
source: Written at the pauses in the milestone sequence (the proposal pick, the plan's out-of-scope list, a change of direction mid-session, the close of a merged branch)
description: Why each decision was made and what was passed over, one entry per decision, plus the outcome, lesson, and client words at the close of every milestone. Read by the timelapse record and by the case study.
related: [PRD.md, DESIGN.md]
tags: [decisions, ai-design-system-demo-app]
---

# ai-design-system-demo-app: Decisions

## Decisions

One decision per entry, numbered in the order they were made. `Instead` names the road not taken and is never blank when a proposal was rejected. A later decision that replaces an earlier one says so in `Supersedes` and leaves the old entry in place. The entry shape is in the `stack-markdown` skill's `template/decision-log.md`.

### D001: Accept the zod findings under @figma/code-connect
- Date: 2026-10-29
- Branch: fix-npm-audit
- Area: stack
- Because: npm audit flags zod 3.x (high, fixed only in 4.6.6) through `@figma/code-connect`, and no code-connect release (2.1.0 is the newest) depends on zod 4. Code-connect is a dev-only command-line tool for publishing the Code Connect mappings; it never reaches the built site, and the memory issue needs oversized input that only Doug would hand it. GitHub's Dependabot showed no open alert for it on 2026-10-29. Revisit when a code-connect release moves to zod 4.
- Instead: An npm `overrides` entry forcing zod 4 under code-connect, passed over because code-connect is written against zod 3's API and the override would sit hidden under every later upgrade.
- Supersedes: none

### D002: Claude Desktop sessions run inside the dev container, reached over SSH
- Date: 2026-11-02
- Branch: desktop-ssh-sessions
- Area: stack
- Because: The setup rolled out from curiouscarbons-site (its DECISIONS.md, D001 to D008): sshd in the image started per connection by `docker exec`, a fixed `ai-design-system-demo-app-dev` container name, the whole transcript folder mounted from `~/.claude/container-projects/ai-design-system-demo-app`, and unsigned commits from Desktop sessions. Applied to every container repo at once at Doug's request instead of waiting for the November 10 review.
- Instead: waiting for the November 10, 2026 review to pick repos one by one.
- Supersedes: none

### D003: osv-scanner in the image replaces the post-push Dependabot read
- Date: 2026-11-03
- Branch: add-osv-scanner
- Area: stack
- Because: The push-time step read Dependabot's alerts after a push, which needed a GitHub sign-in every time and only ever saw `main` (Dependabot scans the default branch). osv-scanner reads every lock file on the branch before the push, platform-only entries included, with no sign-in. From the stack-devcontainer template, version and checksums pinned.
- Instead: keeping the Dependabot read with a sign-in per push, or a lasting GitHub token in the container.
- Supersedes: none

### D004: zod's memory hole is accepted until November 25, 2026, in osv-scanner.toml
- Date: 2026-11-03
- Branch: fix-dependency-scan
- Area: stack
- Because: osv-scanner found GHSA-mrhx-c7xc-m3w5 (CVSS 8.2) in zod 3.25.58, fixed only in zod 4.6.6. zod comes in only through @figma/code-connect, a local development tool that reads this repo's own files, and even its newest release (2.1.0) requires zod 3, so no upgrade fixes it. The exception has an end date, so the finding returns by itself at the November 24 review.
- Instead: forcing zod 4 under Code Connect with an npm override (likely breaks it), or leaving every push blocked until Figma updates.
- Supersedes: none

### D005: Code Connect 2.2.0 brings zod 4, so the zod exception ends
- Date: 2026-12-16
- Branch: dependency-alerts
- Area: stack
- Because: @figma/code-connect 2.2.0 (December 9, 2026) depends on zod 4.6.7, so upgrading it removes zod 3.25.58 and GHSA-mrhx-c7xc-m3w5 with it, which was the "revisit" condition in D001. Doug chose the upgrade over renewing the exception at the December 16, 2026 repo audit. `figma connect parse`, `app:lint`, and the full build pass on 2.2.0. The `osv-scanner.toml` entry (D004) and the `scan-exceptions.json` entry (D001) are removed. The same branch updates cross-spawn, Vite 6.4.6, ws, semver, and typescript-eslint inside their version ranges for the open alerts; glob 13.0.7 and minimatch 10.2.6 (moderate, dev only, under Storybook's docgen plugin) stay until that plugin moves to glob 14.
- Instead: renewing the exception in `osv-scanner.toml` to a later date, passed over because the fix now exists.
- Supersedes: D001, D004
- Confirmed: Doug, "yes" to upgrading Code Connect to 2.2.0 and ending D001 rather than renewing the exception (repo audit decision 3), December 16, 2026

## Milestone close

One entry per merged branch, written before the merge from Doug's answers. "none" is a valid answer for every line; an invented answer is not.

### desktop-ssh-sessions
- Merged: 2026-11-02
- Outcome: Measured on 2026-11-02: the image built and `sshd -t` passed on the new configuration (the rollout's build test).
- Lesson: none
- Client said: none

### add-osv-scanner
- Merged: 2026-11-03
- Outcome: Measured on 2026-11-03: the image built with the checksum check passing and `osv-scanner --version` printed 2.7.0.
- Lesson: none
- Client said: none

### fix-dependency-scan
- Merged: 2026-11-03
- Outcome: Measured on 2026-11-03: osv-scanner went from one high finding (zod) and six medium to six medium, all in development packages; the zod finding is filtered with its reason shown.
- Lesson: none
- Client said: none

### agy-in-container
- Merged: 2026-12-17
- Outcome: Measured on 2026-12-17: the image built with agy's checksum check passing, `agy --version` printed 1.5.32, and AGY_CLI_DISABLE_AUTO_UPDATE was true (the rollout's build test).
- Lesson: none
- Client said: none
- Confirmed: Doug, close lines, 2026-12-17
