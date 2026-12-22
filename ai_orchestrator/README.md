# Gemini + OpenHands Research Development Agent

This subsystem automates software engineering work only for the Taiwan Stock News Research project. It must never label news sentiment or change the scientific design.

## Selected architecture

- Only AI provider: Gemini CLI, authenticated with the user's personal Google account.
- Agent workspace/control center: OpenHands Agent Canvas (self-hosted locally).
- Repository and change history: GitHub.
- Execution: local Agent Canvas backend; scheduled runs only while the local backend and computer are running.
- Cost rule: use the free Google-account Gemini CLI tier only. Do not configure paid API keys, Vertex AI billing, OpenHands Cloud, paid hosting, or paid fallbacks. If quota is exhausted, pause and resume later.

Gemini CLI's official quota page currently lists up to 1,000 model requests per user per day for individual Google-account authentication. This is a provider quota, not a guaranteed service level; per-minute limits and availability controls also apply.

## Start here (Windows)

Follow LOCAL_SETUP_WINDOWS.md. It covers prerequisites, installation, Google sign-in, Agent Canvas setup, workspace isolation, and a first safe test.

## Operating model

1. Read one bounded engineering task from tasks.json.
2. Inspect only the source files required for that task.
3. Propose a plan and list the exact files to change.
4. Work in a dedicated Git branch/worktree. Never edit the active historical data collection process or raw data.
5. Run only repository-owned validation commands.
6. Inspect the complete diff and test output.
7. Open a pull request for code changes. Do not merge automatically until the repository has reliable deterministic gates and the owner explicitly enables that behavior.
8. Update task status only after the result is verified.
9. On quota, network, authentication, or test failure, save the current state and stop. Never switch to a paid service.

## Non-negotiable research boundaries

- ChatGPT web remains the only news sentiment judge. Gemini is not allowed to label, score, classify, or reinterpret news sentiment.
- Do not change the target asset, research question, feature definitions, time alignment, label definitions, sentiment prompt, statistical methodology, or training/OOS split.
- 2023-01-01 through 2025-12-31 is the development/training period.
- 2026-01-01 through 2026-12-31 is held out for final out-of-sample evaluation. Never use it for training, tuning, feature selection, or prompt/rule changes.
- Never delete, truncate, rename, overwrite, regenerate, or backfill raw research data, source responses, backups, checkpoints, or validated sentiment labels.
- Never read, print, copy, upload, or modify secret values.
- Never add a paid dependency or enable billing.

See POLICY.md for the full policy and tasks.json for the engineering backlog.
