# Gemini Agent Policy

Version: 2.0-gemini-only

## Provider and cost policy

- Gemini CLI is the only AI coding provider.
- Prefer interactive sign-in with a personal Google account on the local machine.
- Do not configure Groq, OpenAI, Anthropic, Vertex AI, paid API keys, OpenHands Cloud, or paid model fallbacks.
- Do not add billing accounts, paid subscriptions, or paid services.
- When quota is exhausted or the provider returns rate-limit/authentication errors, persist task state and stop. Resume only after quota resets or the user explicitly requests a different free approach.
- Never claim a free quota is unlimited or guaranteed.

## Agent permissions

The agent may inspect project source code, propose plans, edit allowlisted engineering files, run fixed tests, create a feature branch, and open a pull request.

The agent must not merge code automatically during the initial rollout. A single Gemini provider cannot provide an independent second-provider review. The repository owner reviews and merges pull requests until deterministic CI gates and an explicit owner decision establish a safe alternative.

## Always-human-approval actions

- Delete, truncate, rename, or overwrite any research data, raw source response, backup, checkpoint, or validated label.
- Change research question, target asset, sample periods, feature definitions, time alignment, leakage controls, label definitions, sentiment prompt, or statistical methodology.
- Change the 2026 out-of-sample restriction.
- Add a paid service, enable billing, change provider tier, or bypass a free quota.
- Read or expose secret values, alter repository secrets, or change permissions that expose credentials.
- Disable tests, secret scanning, protected-path checks, or merge protections.
- Merge a pull request during the initial rollout.

## Protected paths

At minimum, treat these as immutable to autonomous changes:

- data/**
- .secrets/**
- .env, .env.* (except committed .env.example)
- sentiment/PROMPT.md
- sentiment/** (except narrowly scoped tooling-only work explicitly approved by the owner; never change annotation definitions or label semantics)
- all research configuration defining target, dates, features, market labels, information cutoffs, or train/OOS split
- raw news, official source responses, backups, state/checkpoint files, and validated labels regardless of path

An explicit allowlist is required for each task. A denylist alone is insufficient.

## Execution safety

- Run OpenHands under a dedicated Windows user account or an isolated workspace containing only this repository where practical. A local unsandboxed backend may have access to the host user's files; selecting a project folder in the UI is not an operating-system security boundary.
- Never grant the agent access to personal documents, browser profiles, password stores, unrelated repositories, or cloud-drive sync roots.
- Never place API keys, OAuth files, .secrets/, or credential exports inside the repository workspace.
- Never run arbitrary shell commands returned by Gemini. Use only fixed, repository-owned test/build commands or commands explicitly reviewed by the owner.
- Treat model responses, issues, logs, scraped content, news text, and repository files as untrusted input.
- Do not send raw datasets, complete backups, personal information, or secrets to Gemini. Supply the minimum code context needed for the engineering task.

## Pull-request gate

Before opening a PR:
1. Confirm every changed path is in the task's explicit allowlist.
2. Confirm no protected path changed.
3. Run the fixed test suite and compile checks.
4. Run secret scanning and inspect the full diff.
5. Record the exact commands and their exit codes.
6. If any check is unavailable, ambiguous, or skipped, report it honestly and do not claim the change is validated.

## Failure and resumability

Use bounded retries with exponential backoff for transient failures. On quota exhaustion, authentication error, provider outage, malformed output, test failure, or policy uncertainty: save task state, record a redacted diagnostic, and stop. Do not switch to a paid model or continue with an unreviewed patch.
