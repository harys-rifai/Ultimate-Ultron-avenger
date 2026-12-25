<div align="center">

<img src="assets/ultron-banner.png" alt="Open Ultron: the glowing red neural orb next to the word ULTRON" width="820">
<img src="assets/ultron-logo.png" alt="Ultron logo" width="200" style="margin-top: 1rem;">

# Talk to your PC or your phone. It answers. Then it does the work.

### One free, open-source AI assistant for Windows and Android. Ask it anything out loud, or switch on **Pilot** and it uses the mouse or the touchscreen for you.

> 🎉 **New: Ultron is on your phone.** Ultron for Android 1.0.6 is out as a test version. **[Download the APK and see what's new](https://github.com/codeWithNitish01/OpenUltron/releases/tag/android-v1.0.6-test)**

| 💻 **On your PC** | 📱 **On your phone** |
| :---: | :---: |
| <img src="assets/pilot-demo.gif" alt="Pilot on Windows: an AI cursor clicks Calculator's buttons by itself and gets 42, then 56" width="400"> | <img src="assets/android-pilot.webp" alt="Pilot on Android, two real runs on a demo page: it scrolls and likes two posts, and it writes a comment and asks before posting it" width="330"> |
| *"Pilot mode. Add 12 and 30."* Then: *"Now multiply 7 by 8."*<br>An AI cursor clicks it all. Nobody touches the mouse. | *"Scroll down to Sam's post and like it."*<br>It scrolls and taps by itself.<br>Before it posts a comment, it asks **Yes or No**. |

**$0. Windows 10/11 and Android. No subscription, no account with us.**

[![Stars](https://img.shields.io/github/stars/codeWithNitish01/OpenUltron?style=social)](https://github.com/codeWithNitish01/OpenUltron/stargazers)
[![License](https://img.shields.io/badge/license-Apache%202.0-green)](LICENSE)
[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)](#on-your-pc-windows)
[![Android](https://img.shields.io/badge/Android-test%20version%201.0.6-3DDC84)](#on-your-phone-android)
[![Price](https://img.shields.io/badge/price-%240-brightgreen)](#is-it-really-free)

**[⚡ Get it](#get-it)** · [Features](#features) · [Architecture](#architecture) · [PC + phone together](#pc-and-phone-together) · [vs. Skydive](#pilot-vs-openai-skydive) · [Privacy](#privacy)

</div>

---

## Demo

Watch Ultron in action:

| Desktop demo | Home dashboard |
|:---:|:---:|
| <img src="assets/ultron-demo.gif" alt="Ultron desktop demo" width="500"> | <img src="assets/home.png" alt="Ultron home dashboard" width="500"> |

<sub>Left: Pilot mode driving Windows apps. Right: Ultron home dashboard with chat, settings, and tools.</sub>

<details>
<summary>🎥 OpenJarvis demo reel</summary>

<img src="assets/openjarvis_demo_reel.webp" alt="OpenJarvis demo reel" width="820">

</details>

---

## Features

OpenUltron is a multi-layer personal AI assistant spanning voice, desktop control, mobile, memory, agents, and 36+ messaging channels.

### Voice assistant

| Feature | Description |
|---------|-------------|
| **Wake word** | "Ultron" (plus variants: ultron, ultran, altron, iron throne, etc.) with prefixes hey/hi/ok/okay. Local `openWakeWord` — audio never leaves your PC. |
| **Speech-to-text** | `faster-whisper` (`tiny.en` for wake burst, `base` for commands). VAD filter, hotwords, configurable language (`ULTRON_STT_LANGUAGE`). |
| **Text-to-speech** | Edge TTS neural voices (`en-US-ChristopherNeural` default, Hindi voice for Devanagari/Hinglish). Metallic voice FX via scipy comb filter + echo + low-pass + ring mod. Offline fallback: Windows SAPI / espeak-ng. |
| **Voice ID** | WeSpeaker ResNet34 speaker verification (ONNX, VoxCeleb). Enroll from 3 voice clips; owner verified before actions and before pending-action "yes". |
| **Languages** | English, Hindi (Devanagari/Hinglish detection), Brazilian Portuguese. `ULTRON_REPLY_LANGUAGE` forces reply language. |

### AI models & inference

| Feature | Description |
|---------|-------------|
| **OmniRoute gateway** | Local OpenAI-compatible gateway (`127.0.0.1:20128`). Routes to free models (NVIDIA Nemotron, OpenRouter `:free`) with local Ollama fallback. Combo name `ultron-free`. |
| **Direct cloud providers** | OpenAI (`gpt-6-luna`), Gemini (`gemini-3.8-flash`), Claude (`claude-haiku-5-5`), GLM (`glm-5.3-flash`), DeepSeek (`deepseek-chat`), OpenRouter, NVIDIA (`nemotron-3.5-lightning-30b-a3b`), Custom (`ULTRON_API_BASE`). Select via `ULTRON_PROVIDER`. |
| **Local models** | Ollama engine (`/api/chat`, context 16K, tool-calling with control-token filtering). gemma.cpp via pygemma (in-process CPU). NVIDIA NIM. Nexa shim. |
| **OpenAI-compatible engines** | vLLM, SGLang, llama.cpp, MLX, LM Studio, Exo, Uzu, Apple Foundation Models, Lemonade — all auto-registered via LiteLLM-compatible adapters. |
| **Multi-engine routing** | Routes by model name prefix across engines. Cloud prefixes detected automatically (`gpt-`, `claude-`, `gemini-`, `openrouter/`, etc.). |

### Pilot — AI drives your PC

| Feature | Description |
|---------|-------------|
| **Desktop control** | Windows UI Automation: `desktop_elements`, `desktop_click`, `desktop_point` (screenshot + numbered tags + vision model), `desktop_scroll`, `desktop_drag`, `desktop_type`, `desktop_keys` (Ctrl+S, Alt+Tab, F12, etc.). Password fields never typed. Risky actions need user "yes". |
| **PC control** | `open_app`, `open_website`, `system_status` (CPU/RAM/disk/top apps via psutil), `close_app`, `clean_temp_files`, `startup_apps`, `set_startup_app`. |
| **Browser control** | Ultron's own Edge/Chrome profile: `browser_open`, `browser_read`, `browser_click`, `browser_type`, `browser_key`, `browser_devtools` (F12). Passwords refused. |
| **Pilot mode** | Talk — Ultron drives the PC one command per line (`open "App"`, `click "Name"`, `point "look"`, `type "text"`, `press KEYS`, `scroll`, `wait MS`, `say "reply"`, `done "summary"`). Model: NVIDIA Qwen via OmniRoute, falls back to brain then local Ollama. Stop: Esc twice or move mouse >40px. |
| **Floating cursor** | Overlay cursor renders during Pilot; `pilot_pill` pill UI. Windows-only. |
| **Sentinel mode** | Orb vs humanoid 3D hologram look, saved to `ultron-look.json`. Voice state drives hologram reactions. |

### HUD / Desktop UI

| Feature | Description |
|---------|-------------|
| **Floating orb** | Always-on-top tkinter orb (transparent, drag-to-move, click=open HUD). Neural orb animations from `widget_orb/*.webp`. State-driven opacity/frames. |
| **HUD window** | Full-screen HUD in Edge app mode. Chat, Dashboard, Settings, Agents, Data Sources, Logs, Get Started, Ultron pages. |
| **Float HUD** | Shrinks HUD to small always-on-top camera. |
| **Tray icon** | Background desktop app with tray icon, autostart (Windows Run key / Linux `.desktop`). |
| **Humanoid mode** | Say *"Ultron, humanoid mode"* or pick in Settings → Look. |

### Memory

| Feature | Description |
|---------|-------------|
| **Short-term memory** | Conversation history (last 12 turns), pending drafts, recent PC actions, memory facts injected into guard prompt. |
| **Long-term fact memory** | Background fact extraction via LLM. Event-bus driven (`CHAT_EXCHANGE_COMPLETED`). Per-fact provenance trust tiers (auto/trusted/untrusted). Quarantined facts excluded from recall. |
| **Local fact store** | JSONL append-only store, atomic write+rename, cross-process file locking, max 1000 facts, dedupe, trust-tier promotion. |
| **RAG / retrieval** | SQLite FTS5 BM25 (default, `~/.openjarvis/memory.db`), FAISS dense cosine, ColBERTv2 late-interaction MaxSim, BM25 Okapi, RRF hybrid fusion, knowledge graph, dense embeddings, chunking, ingest. |
| **Memory API** | `POST /v1/memory/store`, `POST /v1/memory/search`, `GET /v1/memory/stats`, `GET /v1/memory/config`, `POST /v1/memory/index`. |

### Tools (46+ registered)

| Tool | Purpose |
|------|---------|
| `db_query` | SQLite (read-only default) + PostgreSQL via psycopg2. Read-only enforcement, dangerous keyword blocking, max_rows cap. |
| `browser` | Playwright browser automation (navigate, click, type, screenshot, extract). |
| `file_read` / `file_write` | Read/write files with size caps and sensitive-file blocking. |
| `web_search` | You.com, Tavily, Serply, Firecrawl, DuckDuckGo fallback. URL fetch. |
| `code_interpreter` | Python in hardened subprocess (AST allowlist, resource limits). |
| `code_interpreter_docker` | Python in disposable Docker container. |
| `shell_exec` | Sanitized shell commands (300s max, 100 KB output cap). |
| `calculator` / `think` / `repl` | Safe math, reasoning scratchpad, persistent Python REPL. |
| `apply_patch` / `git_tool` | Unified diff application, Git operations. |
| `http_request` | HTTP with SSRF protection. |
| `image_tool` / `pdf_tool` / `audio_tool` | Media operations. |
| `weather` / `fx_macro` | Weather, FX/macro data. |
| `llm_tool` | Delegate sub-query to engine. |
| `memory_store/retrieve/search/index` | Memory operations. |
| `knowledge_search/sql/scan_chunks` | RAG knowledge base (used by Deep Research). |
| `channel_send/list/status` | Messaging channels. |
| `schedule_task/list/pause/resume/cancel` | Scheduled tasks. |
| `mcp_adapter` | External MCP servers. |
| `agent_tools` | Agent spawn/list/kill/send. |
| `skill_manage` / `user_profile_manage` | Skill management, MEMORY.md/USER.md updates. |
| `proactive_tools` / `digest_collect` | Proactive actions, morning digest. |
| `desktop_control` / `pc_control` / `browser_control` | Desktop/browser automation tools. |

### Agents (31+)

| Agent | Description |
|-------|-------------|
| `simple` | Single-turn, no tools. |
| `orchestrator` | Multi-turn tool-calling loop (function_calling + structured modes). |
| `native_react` | ReAct Thought/Action/Observation. |
| `native_openhands` | CodeAct code execution + tools. |
| `rlm` | Recursive LM with persistent REPL. |
| `openhands` | Wraps openhands-sdk. |
| `claude_code` | Claude Agent SDK via Node.js. |
| `opencode` | opencode on local engine. |
| `operative` | Persistent scheduled agent with state. |
| `monitor_operative` | Long-horizon agent: memory extraction, observation compression, retrieval strategy, task decomposition. |
| `deep_research` | Multi-hop research with citations (knowledge_search, knowledge_sql, scan_chunks, think, web_search). |
| `channel_agent` | Channel-backed agent. |
| `proactive_agent` | Proactive agent. |
| `morning_digest` | Daily morning brief. |
| **Persistent persona** | SOUL.md, MEMORY.md, USER.md injected into system prompts. Named personas in `~/.openjarvis/personas/<name>/`. |

### Channels — 36+ messaging platforms

All disabled by default. Enable via `[channel] enabled = true` in config.

| Channel | Platform | Auth |
|---------|----------|------|
| telegram | Telegram Bot | Bot token |
| discord | Discord Bot | Bot token |
| slack | Slack Web API | Bot + App tokens |
| whatsapp | WhatsApp Business API | API token |
| whatsapp_baileys | WhatsApp (Baileys Node bridge) | QR code |
| sendblue | iMessage/SMS | API key + secret (+ngrok) |
| email | SMTP/IMAP | Credentials |
| gmail | Gmail | — |
| signal | Signal | Signal CLI |
| google_chat | Google Chat | Service account |
| irc | IRC | — |
| webchat | Browser chat | — |
| teams | MS Teams | Bot credentials |
| matrix | Matrix | Homeserver + token |
| mattermost | Mattermost | Bot token |
| feishu | Feishu/Lark | App creds |
| bluebubbles | iMessage | BlueBubbles server |
| line | LINE | Access token |
| viber | Viber | Auth token |
| messenger | FB Messenger | Page token |
| reddit | Reddit | OAuth |
| mastodon | Mastodon | Access token |
| xmpp | XMPP | JID + password |
| rocketchat | Rocket.Chat | Creds |
| zulip | Zulip | Bot email + key |
| twitch | Twitch | OAuth |
| nostr | Nostr | nsec private key |
| imessage_daemon | iMessage daemon | — |

API: `GET/POST /v1/channels`, `POST /v1/channels/send`, `GET /v1/channels/status`. Webhook routes for SendBlue/Twilio/Bluebubbles/WhatsApp.

### Connectors — data sources

Gmail, Google Calendar, Google Drive, Google Contacts, Google Tasks, Slack, Spotify, Strava, iMessage, Apple Calendar/Contacts/Health/Music/Notes, Notion, Obsidian, Dropbox, Outlook, GitHub Notifications, Granola, Oura, HackerNews, News RSS, Weather, WhatsApp, attachment store, embedding store, pipeline, retriever, sync engine.

### Security

| Feature | Description |
|---------|-------------|
| **Voice ID gate** | Owner voice verification before actions and pending-action confirmation. |
| **Guardrails** | GuardrailsEngine wraps any inference engine. WARN/REDACT/BLOCK modes. Scans input + output. |
| **Secret scanner** | Detects API keys (sk-, sk-ant-, AKIA, ghp_, stripe, PEM), passwords, DB connection strings, Slack tokens. |
| **PII scanner** | SSN, credit cards (Visa/MC/Amex), email, phone, IPv4. |
| **Prompt injection scanning** | InjectionScanner, taint analysis. |
| **File policy** | Blocks `.env`, `*.pem`, `*.key`, `id_rsa`, `credentials.*`, `.htpasswd`, `.pgpass`, `.netrc`. |
| **SSRF protection** | For browser + web_search URL fetch. |
| **Subprocess sandbox** | Sandboxed shell execution. |
| **RBAC capabilities** | Capability policies (shared/server profiles, default_deny), per-identity policy. |
| **Rate limiter** | Per-identity + tool rate limits. |
| **Audit log** | SQLite append-only audit log (`~/.openjarvis/audit.db`). |
| **PostgreSQL audit** | `PostgresAuditMiddleware` records tool calls and chat to PostgreSQL. |
| **Approval gates** | Risky PC/browser/email actions prepared then executed only after clear user "yes". Draft emails never auto-send. |
| **Owner lock** | Gates self-dev, restart, tool changes. |

### Mobile (Android)

| Feature | Description |
|---------|-------------|
| **Android app** | Tauri-based Android app (test version 1.0.6). Runs on Xiaomi, Honor, Samsung, Motorola, Pixel. |
| **Three ways to think** | Link PC, free AI key (OpenRouter/NVIDIA/Google), or on-device Gemma (2.5 GB, private, airplane mode). |
| **Pilot on phone** | Reads screen buttons, taps, scrolls, types. STOP button always visible. Refuses banking/payment/password apps. Android 11+. |
| **Camera** | Translate menus, identify objects, count calories (front/back/both camera). |
| **Memory on phone** | Stays on device. Passwords, codes, card numbers never kept. |
| **Phone-PC linking** | QR code pairing over Tailscale. Phone uses PC's AI, tools, voice. Shared chat history. |

### Desktop app (`src/ultron/ultron_desktop.py`)

- Tray icon, autostart, ensures OmniRoute + Ollama + Ultron server + HUD services.
- Port-picking (8000/5173 fallbacks).
- Mic handling with VAD, echo/barge-in detection, 8s follow-up listening window.
- Whisper-based wake word, Voice ID, Mouth TTS queue.
- Brain streaming chat, Ears listening loop.
- Widget orb, HUD window management (focus, float).

### API server (`src/ultron/server/`)

| File | Purpose |
|------|---------|
| `app.py` | FastAPI factory: CORS, auth middleware, phone_link guard, PostgresAuditMiddleware, security middleware, timezone middleware, PostHog analytics, static SPA serving, graceful shutdown. |
| `api_routes.py` | Agents, memory, traces, telemetry, skills, sessions, budget, metrics, WebSocket, speech, feedback, optimize routes. |
| `ultron_brain.py` | Brain: chat, tools, Gmail drafts (read-only IMAP PEEK, drafts pending user "yes"), weather (Nominatim + Open-Meteo), web search (ddgs), instant commands, pilot/sentinel/vision integration, diagnostics, phone pairing, history. |
| `cloud_router.py` | Direct cloud routing by model prefix. |
| `ws_bridge.py` | WebSocket bridge for real-time HUD communication. |
| `auth_middleware.py` | Authentication middleware. |
| `session_store.py` | Session storage. |
| `desktop_control.py` / `pc_control.py` / `browser_control.py` / `pilot_mode.py` | Desktop/browser/Pilot control. |
| `sentinel_mode.py` | Orb/humanoid look toggle. |
| `postgres_audit.py` | PostgreSQL audit middleware. |
| `bugbounty.py` | Scoped recon sessions, out-of-scope refusal, no auto-report. |
| `self_dev.py` | Self-modification (opt-in `ULTRON_SELF_DEV=1`). |

### Scheduler

- `TaskScheduler`: cron/interval/once tasks.
- Morning brief (reminders + daily morning brief).
- Scheduled-monitor agent docs.

### Telemetry & traces

- `TelemetryAggregator`: requests, tokens, latency, energy/GPU metrics, energy per token.
- Prometheus metrics endpoint (`/v1/metrics`).
- `TraceStore`: trace storage.
- PostHog analytics.
- GPU metrics auto-detect (NVIDIA, AMD, Apple).

### Learning / optimization

- Routing policy, intelligence policy, skill discovery.
- Optimize store at `~/.openjarvis/optimize.db`.
- `GET /v1/learning/stats`, `GET /v1/learning/policy`, `POST /v1/optimize/runs`.

### Self-dev

- Ultron can change its own code (opt-in `ULTRON_SELF_DEV=1`).
- Actions: start/note/go/apply/stop/test/syscheck/list.
- Minimal, surgical edits (Ponytail/Karpathy guidelines).

### Bug bounty

- Scoped recon sessions, `bugbounty_scope/recon/findings/report` tools.
- Out-of-scope refusal, no auto-report.
- `ULTRON_DISABLE_BUGBOUNTY` env.

### MCP & A2A

- External MCP servers via `mcp_adapter.py`.
- Agent-to-agent protocol (`src/ultron/a2a/`).

### CLI

- `ultron ask`, `ultron chat`, `ultron serve`, `ultron gui`, `ultron doctor`, `ultron memory`, `ultron channel`, `ultron agents`.
- Interactive picker.

### Python SDK

- `Ultron` class: `ask`, `ask_full`, `memory.index/search/stats`.

### Energy monitor

- Telemetry energy endpoints (`/v1/telemetry/energy`).

---

## Installation

### Requirements

| | |
|---|---|
| OS | Windows 10/11 for Pilot and most PC control. Desktop orb runs on Windows and Linux. Server, CLI, HUD run on macOS. |
| Python | 3.11 – 3.13 |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Python package manager |
| [Node.js](https://nodejs.org) 22.22+ | HUD frontend + OmniRoute |
| [Ollama](https://ollama.com/download) | Local models (optional but recommended) |
| [Rust](https://rustup.rs) | Only for the native extension (`--group desktop-native`) |
| Microphone | For voice |

### 1. Clone & install Python deps

```bash
git clone https://github.com/codeWithNitish01/OpenUltron.git
cd OpenUltron
uv sync --extra desktop --extra voice --extra ultron-desktop --extra browser
cd frontend && npx -y npm@11.19.0 install && cd ..
```

Drop `--group desktop-native` if you don't have Rust; everything still works, a little slower.

### 2. Local LLM (Ollama) — optional but recommended

```bash
ollama pull qwen3.5:2b
ollama run qwen3.5:2b "Say hi in five words"
```

### 3. Free API key (NVIDIA Nemotron)

Go to [build.nvidia.com](https://build.nvidia.com), create a free account, get an API key starting with `nvapi-`.

Optional: OpenRouter key (`sk-or-`) from [openrouter.ai](https://openrouter.ai).

### 4. Keys file

Create `~/.openjarvis/cloud-keys.env` (Windows: `C:\Users\<you>\.openjarvis\cloud-keys.env`):

```ini
NVIDIA_API_KEY=nvapi-xxxxxxxx
OPENROUTER_API_KEY=sk-or-xxxxxxxx
ULTRON_CREATOR=YourName
```

### 5. Run

**Windows (desktop app with orb):**
```powershell
.venv\Scripts\pythonw.exe -m ultron.ultron_desktop --open
```
or double-click **`Start Ultron.cmd`**.

**Any OS (server + HUD in browser):**
```bash
uv run ultron gui
```
Open **http://localhost:5173/ultron**.

**Terminal chat:**
```bash
uv run ultron
```

Say **"Ultron"**, then your question. Or say **"pilot mode"** to let it drive your PC.

---

## App architecture layout

```
 OpenUltron Architecture
 ┌─────────────────────────────────────────────────────────────────────────┐
 │  CLIENTS                                                                │
 │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────┐   │
 │  │ Desktop HUD │  │ Android App │  │ Terminal / CLI (ultron)     │   │
 │  │ (Vite + TS) │  │ (Tauri)     │  │                             │   │
 │  └──────┬──────┘  └──────┬──────┘  └──────────────┬──────────────┘   │
 │         │                │                         │                  │
 └─────────┼────────────────┼─────────────────────────┼──────────────────┘
           │ HTTP/WebSocket │ QR-code + Tailscale     │ stdio/CLI        │
           ▼                ▼                         ▼                  │
 ┌─────────────────────────────────────────────────────────────────────────┐
 │  API LAYER — FastAPI (src/ultron/server/)                              │
 │  REST routes · WebSocket bridge · Auth middleware · Session store ·     │
 │  Postgres audit · Phone link · CORS · Static SPA                        │
 └─────────────────────────────────────────────────────────────────────────┘
           │                │                         │                  │
 ┌─────────┴────────────────┴─────────────────────────┴──────────────────┐
 │  BRAIN / ENGINE LAYER                                                  │
 │  ultron_brain · cloud_router · OmniRoute · Ollama · vLLM ·             │
 │  gemma.cpp · NIM · LiteLLM · Apple FM · Nexa · Lemonade                │
 └─────────────────────────────────────────────────────────────────────────┘
           │                │                         │                  │
 ┌─────────────────────────────────────────────────────────────────────────┐
 │  TOOL LAYER — 46+ tools (src/ultron/tools/)                            │
 │  db_query · browser · file_read/write · web_search · code_interpreter  │
 │  shell_exec · memory · knowledge · channel · mcp_adapter · agent_tools │
 └─────────────────────────────────────────────────────────────────────────┘
           │                │                         │                  │
 ┌─────────────────────────────────────────────────────────────────────────┐
 │  DATABASE LAYER — PostgreSQL (port 5006)                               │
 │  Host: localhost    Port: 5006                                         │
 │  DB name: ultron_db                                                    │
 │  User: postgres                                                        │
 │  Password: Password09!                                                 │
 │  Connection URL:                                                       │
 │  postgresql://postgres:Password09!@localhost:5006/ultron_db            │
 │                                                                        │
 │  Tool: db_query (src/ultron/tools/db_query.py)                         │
 │  - SQLite (default, in-memory)                                         │
 │  - PostgreSQL via psycopg2 (install psycopg2-binary)                   │
 │  - Read-only enforcement, dangerous keyword blocking                   │
 └─────────────────────────────────────────────────────────────────────────┘
```

### Layer details

| Layer | Location | Responsibility |
|-------|----------|----------------|
| **Clients** | `frontend/src`, `desktop/`, `android/` | User-facing HUD, desktop tray/orb, Android app, terminal CLI |
| **API Layer** | `src/ultron/server/` | FastAPI server: REST routes, WebSocket bridge, auth middleware, session store, Postgres audit |
| **Brain / Engine** | `src/ultron/engine/`, `src/ultron/ultron_brain.py`, `src/ultron/cloud_router.py` | AI orchestration, LLM engine routing, OmniRoute free-model gateway |
| **Tool Layer** | `src/ultron/tools/` | 46+ executable tools: db_query, browser, file I/O, web search, code interpreter, MCP adapter, etc. |
| **Agents** | `src/ultron/agents/` | 31+ agents: simple, orchestrator, ReAct, OpenHands, deep_research, operative, monitor_operative, etc. |
| **Memory** | `src/ultron/memory/`, `src/ultron/tools/storage/` | Short-term + long-term fact memory, RAG (SQLite FTS5, FAISS, ColBERT, BM25, hybrid) |
| **Security** | `src/ultron/security/` | Voice ID, guardrails, secret/PII scanning, injection detection, audit log, approval gates |
| **Channels** | `src/ultron/channels/` | 36+ messaging platforms |
| **Connectors** | `src/ultron/connectors/` | Gmail, Calendar, Drive, Slack, Spotify, Notion, Obsidian, Dropbox, etc. |
| **Infrastructure** | `rust/`, `scripts/`, `deploy/`, `configs/` | Native Rust extensions, install scripts, deployment configs, example configs |

### Key files

- `src/ultron/server/app.py` — FastAPI application entry point
- `src/ultron/server/api_routes.py` — REST API endpoints
- `src/ultron/server/ws_bridge.py` — WebSocket bridge for HUD
- `src/ultron/server/auth_middleware.py` — Authentication middleware
- `src/ultron/server/session_store.py` — Session storage
- `src/ultron/ultron_brain.py` — Assistant brain / AI orchestration
- `src/ultron/cloud_router.py` — Cloud model routing
- `src/ultron/tools/db_query.py` — SQLite + PostgreSQL query tool
- `frontend/src/` — Vite + TypeScript frontend
- `desktop/` — Tauri desktop app (tray icon, orb, wake word)
- `android/` — Android client app
- `rust/crates/ultron-python` — Native PyO3 Rust extension
- `configs/` — Example configuration files
- `deploy/` — Deployment configurations
- `scripts/install` — Installer scripts

### Database connection for `db_query`

Install `psycopg2-binary` first:

```
uv pip install psycopg2-binary
```

Then use this connection URL:

```
postgresql://postgres:Password09!@localhost:5006/ultron_db
```

---

## PC and phone together

Scan a QR code once, and the phone uses your PC's AI, its tools and its voice, with one shared chat history. Ask about your calendar from the kitchen, and the PC looks it up. When the PC is off, the phone carries on by itself and adds its chats to the history later.

The link runs over [Tailscale](https://tailscale.com), so only your own devices can reach your PC. [How to link them](android/README.md#link-your-pc-once).

---

## Pilot vs. OpenAI Skydive

| | OpenAI Skydive | **Open Ultron** |
|---|---|---|
| Price | Paid ChatGPT Pro or Business Premium plan | **Free** |
| Runs on | macOS and Windows | **Windows 10/11 and Android** |
| Region limits | Pro: not yet in the EEA, UK or Switzerland | **None from us** |
| Open source | No | **Yes, Apache 2.0** |
| Works without internet | Not stated | **The voice assistant does** (local model). Pilot needs a model to plan clicks. |
| How it sees your screen | Live video of your whole desktop | Button and field names as text, plus one picture of a window only when an icon has no name |
| Asks before risky actions | Yes | Yes |
| Stop it | Esc twice, or take the mouse | Esc twice, or move the mouse |
| Ignores other voices | Not stated | **Yes** |

<sub>Skydive details from [OpenAI's announcement](https://openai.com/index/meet-skydive/), checked December 17, 2026. Open Ultron is not affiliated with OpenAI.</sub>

---

## Privacy

**On the PC**

- Everything listens on `127.0.0.1` only. Telemetry from upstream is switched off.
- Your wake word, speech-to-text and voiceprint stay on your PC. Only the text of your request goes to the AI model you chose.
- API keys, one-time codes and card numbers are scrubbed before anything reaches a cloud model.
- "What's on my screen" uses a **local** vision model; screenshots never leave your PC.
- Vision mode sends one webcam frame per question to a free cloud vision model. Never saved.
- Pilot sends button names to the AI. Only to click an icon with no name does it send one picture of that one window, never while a password field is showing.

**On the phone**

- What you ask goes only to the AI you chose. With Gemma it stays on the phone.
- Web searches go to DuckDuckGo or Wikipedia, news to Google News, city to Open-Meteo. No key or account sent with them.
- Speech-to-text uses your phone's own speech service.
- Pilot sends screen words to your AI. Card numbers and one-time codes hidden first.

Full write-up: [SECURITY-ASSESSMENT.md](SECURITY-ASSESSMENT.md).

---

## FAQ

**Will it pay for things on its own?** No. It asks for your "yes" before clicks that buy, send, delete or install, and it never types passwords, PINs or card numbers.

**Is it safe to leave on?** With Voice ID on, it answers only voices it recognises as yours. It stops when you press Esc twice or touch the mouse, and switches Pilot off after 5 quiet minutes.

**Does Pilot work on macOS or Linux?** Not yet. It uses Windows UI Automation.

**Is it really free?** Yes. NVIDIA and OpenRouter both offer free, rate-limited tiers, and Ollama is free and fully local. You never need a credit card.

**Does it need a GPU?** No. Speech-to-text runs on the CPU. A 4 GB GPU makes the local fallback model faster.

---

## Contributing

```bash
uv sync --extra dev
uv run pytest tests/ -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Most wanted: testing the Android app on real phones, Pilot on macOS/Linux, more instant commands, new wake-word variants, translations, new voices.

## Roadmap

- [x] Pilot mode: Ultron drives your Windows PC
- [x] Ultron for Android, with Pilot on the phone (test version)
- [ ] "Hey Ultron" on Android while the app is closed
- [ ] Contacts and calendar on Android
- [ ] Ultron for Android out of testing
- [ ] One-click Windows installer
- [ ] Pilot on macOS and Linux
- [x] Linux desktop orb
- [ ] macOS desktop orb
- [ ] Custom wake words from the settings drawer
- [ ] More free providers in the default OmniRoute combo

---

## Credits: OpenJarvis

Open Ultron is built on **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis)**, developed at Stanford's Hazy Research and Scaling Intelligence Lab.

**What comes from OpenJarvis:** the framework: engine layer (Ollama, vLLM, cloud engines), agents, tools and registries, memory and storage backends, skills, connectors, channels, presets, eval suite, learning loop, Rust security crates, CLI, base web/desktop UI.

**What Open Ultron adds:** voice assistant layer, Android app, Pilot: desktop orb and tray app, offline wake word, holographic HUD, Pilot mode, OmniRoute free-model engine with local fallback, assistant brain and tools, Ultron voice, Telegram voice notes, secret redaction, telemetry removal.

Open Ultron is a derivative work used under the [Apache License 2.0](LICENSE).

## License

[Apache 2.0](LICENSE)
