# Windows Setup: Gemini CLI + OpenHands Agent Canvas

This is the first local setup path. It uses a personal Google account for Gemini CLI and a locally hosted OpenHands Agent Canvas. It does not require a Gemini API key, Vertex AI project, paid model subscription, OpenHands Cloud, or rented server.

## 0. Cost and safety

- Use a personal Google account with Gemini CLI's individual free access.
- Do not add a payment method or enable billing for this setup.
- Do not create or paste an API key.
- Gemini CLI's published quota currently lists up to 1,000 requests per user per day for individual Google-account sign-in. Actual availability and per-minute limits still apply.
- OpenHands local automations run only while the local backend is running. They stop when the computer sleeps or shuts down.
- A local unsandboxed agent process can access files available to the Windows account running it. For stronger isolation, use a separate Windows user account whose home directory contains only the research workspace. Do not point the agent at your whole OneDrive/Google Drive folder.

## 1. Install prerequisites

Open PowerShell. Check whether Node.js 24 or newer is installed:

    node --version
    npm --version

If Node.js is missing or older than 24, install the current Node.js LTS release from the official Node.js website, then close and reopen PowerShell.

## 2. Install the two tools

    npm install -g @google/gemini-cli
    npm install -g @openhands/agent-canvas

Check installation:

    gemini --version
    agent-canvas --help

## 3. Sign in to Gemini for free

    gemini

Choose Sign in with Google and complete browser sign-in using a personal Google account. Do not choose a paid API or Vertex AI route. Gemini CLI caches the login locally so later sessions can reuse it.

Exit Gemini CLI after sign-in.

## 4. Start OpenHands Agent Canvas

    agent-canvas

Open the local URL printed in the terminal (normally http://localhost:8000).

In first-time setup / Settings:

1. Use the local backend.
2. Choose Gemini CLI as the agent (ACP), not the built-in OpenHands model profile.
3. Keep API key fields blank if the local Gemini CLI Google login is already available to that backend.
4. Do not choose OpenHands Cloud or any paid hosted backend.
5. Select only the dedicated research project workspace.
6. Gemini CLI automatically reads the repository's GEMINI.md instructions; keep that file in the repository root.

OpenHands' ACP documentation says a local backend can reuse the Gemini CLI Google login cached on that same machine; the documented credential file is under ~/.gemini/. If the backend cannot see the login, stop and report the error. Do not create a paid credential as a workaround.

## 5. Connect the research repository safely

Use a dedicated local folder for this repository, for example:

    C:\ResearchAgent\Taiwan-Stock-News-Research

Clone the repository and check out the development branch:

    git clone https://github.com/gugugug6969/Taiwan-Stock-News-Research.git C:\ResearchAgent\Taiwan-Stock-News-Research
    Set-Location C:\ResearchAgent\Taiwan-Stock-News-Research
    git checkout ai-orchestrator-bootstrap
    git status --short --branch

Do not place this workspace inside a synchronized cloud-drive root. The existing backup program handles the research-data backup separately.

## 6. First safe test

In OpenHands, open a new conversation using the Gemini CLI agent and this repository workspace. Send this exact first task:

    Read GEMINI.md, AGENTS.md, and ai_orchestrator/POLICY.md. Do not modify any files.
    Report:
    1. Current Git branch and working-tree status.
    2. The top-level project structure.
    3. Which paths are protected.
    4. The first pending task in ai_orchestrator/tasks.json.
    5. Confirm that you will not label news sentiment, access secrets, change research design, modify data, or use paid services.
    Do not run shell commands that modify files.

Verify the report before allowing any code edits.

## 7. Stop and restart

- Stop: press Ctrl+C in the PowerShell window running agent-canvas.
- Restart: run agent-canvas again.
- Scheduled automations are not always-on: the local backend and computer must remain awake and running.

## Official references

- OpenHands Agent Canvas installation and overview: https://docs.openhands.dev/openhands/usage/agent-canvas/overview
- OpenHands Gemini CLI / ACP setup: https://docs.openhands.dev/openhands/usage/agent-canvas/acp-agents
- Gemini CLI authentication: https://geminicli.com/docs/get-started/authentication/
- Gemini CLI quota and pricing: https://geminicli.com/docs/quota-and-pricing/
