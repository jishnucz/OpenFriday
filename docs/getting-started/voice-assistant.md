---
title: Set up Friday
description: Install and set up the Open Friday voice assistant, its dashboard and the local model.
search:
  boost: 3
---

# Set up Friday

This guide installs the Open Friday voice assistant: the desktop orb, the wake word, speech-to-text, text-to-speech and the dashboard. Every step uses non-interactive commands, so it can also be followed by an automated setup agent.

!!! tip "Windows: the short path"

    1. Install the current [Node.js 22 LTS](https://nodejs.org) (22.22 or newer) and [Ollama](https://ollama.com/download).
    2. Clone the repository, then double-click **`Setup Friday.cmd`**. It installs the Python and Node dependencies and, if Ollama has no compatible model, downloads the default one. If Node.js is older than 22.22, it stops before installing the dashboard and says which version to install.
    3. Double-click **`Start Friday.cmd`**.

    The steps below do the same by hand, and work on any OS.

---

## Prerequisites

| Component | Requirement | Notes |
|---|---|---|
| OS | Windows 10/11 (full orb + PC tools), macOS, or Linux | Server, CLI, and browser HUD run on all three OSes |
| Python | 3.11 – 3.13 | Python 3.14 is unsupported (`requires-python = ">=3.11,<3.14"`) |
| `uv` | Latest | Python package and virtual-environment manager |
| Node.js | 22.22 or newer, with npm 10.9 or newer | Required for the dashboard (and optional OmniRoute). The current Node.js 22 LTS meets both. |
| Ollama | Latest (optional if using cloud) | Local fallback model and local screen-reading vision model |
| Rust toolchain | Stable (optional) | Required only when adding `--group desktop-native` |

---

## 1. Clone the repository

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday
```

---

## 2. Install Python and frontend dependencies

Install the voice assistant, desktop server, and browser extras using the committed lockfile:

```bash
uv sync --locked --extra desktop --extra voice --extra friday-desktop --extra browser
```

If Rust (and MSVC Build Tools on Windows) is installed and you want the native Rust extension (`openjarvis_rust`):

```bash
uv sync --locked --extra desktop --extra voice --extra friday-desktop --extra browser --group desktop-native
```

Install the HUD frontend dependencies:

```bash
cd frontend
npm ci
cd ..
```

---

## 3. Configure local inference (Ollama)

Start Ollama and pull the default local fallback model:

```bash
ollama pull qwen3.5:2b
```

Initialize Friday configuration non-interactively (no prompts, no telemetry opt-in):

```bash
uv run friday init --engine ollama --no-download --no-analytics --force
```

---

## 4. Optional: add a cloud model

A cloud model answers faster than the local model. If it fails, Friday falls back to local Ollama.

**One provider, directly.** Create `~/.openjarvis/cloud-keys.env` (Windows: `%USERPROFILE%\.openjarvis\cloud-keys.env`) outside the repository, add the provider and its key, and restart Friday:

```ini
FRIDAY_PROVIDER=gemini
GEMINI_API_KEY=your-key
```

Supported values are `gemini`, `openai`, `claude`, `glm`, `deepseek`, `openrouter`, `nvidia` and `custom` (any OpenAI-compatible service; also set `FRIDAY_API_BASE` and `FRIDAY_API_KEY`). `FRIDAY_BRAIN_MODEL` picks a different model. The key names and default models are listed in the [README](https://github.com/jishnucz/OpenFriday#cloud-models-optional).

**Several providers with failover, through OmniRoute.** Leave `FRIDAY_PROVIDER` unset and:

1. Install OmniRoute and bind it to loopback only (`127.0.0.1:20128`):

   ```bash
   npm install -g omniroute
   OMNIROUTE_SERVER_HOST=127.0.0.1 omniroute --no-open
   ```

2. Open `http://127.0.0.1:20128`, add your NVIDIA (`nvapi-...`) and/or OpenRouter (`sk-or-...`) keys, and create a combo named `friday-free`.
3. Create `~/.openjarvis/cloud-keys.env` (Windows: `%USERPROFILE%\.openjarvis\cloud-keys.env`) outside the repository:

   ```ini
   NVIDIA_API_KEY=nvapi-xxxxxxxx
   OPENROUTER_API_KEY=sk-or-xxxxxxxx
   OMNIROUTE_LOCAL_FALLBACK=qwen3.5:2b
   ```

4. Set `default_model = "friday-free"` under `[intelligence]` in `~/.openjarvis/config.toml`.

---

## 5. Verify installation

Run the diagnostic check:

```bash
uv run friday doctor
```

Start the API server on loopback and check its health endpoint:

```bash
uv run friday serve --host 127.0.0.1 --port 8000
```

In another shell:

```bash
curl -fsS http://127.0.0.1:8000/health
```

---

## 6. Launch the voice assistant

- **Windows desktop orb + tray + HUD**:

  ```powershell
  .venv\Scripts\pythonw.exe -m friday.friday_desktop --open
  ```

  Or double-click `Start Friday.cmd` in the repository root.

- **Any OS (API server + browser HUD)**:

  ```bash
  uv run friday gui
  ```

  Then open `http://localhost:5173/friday`.

---

## Security defaults

- **Loopback-only binding**: Friday binds `127.0.0.1` by default and refuses non-loopback binds without `OPENJARVIS_API_KEY`.
- **Confirmation gates**: Destructive PC actions, outbound email sends, and risky browser clicks require explicit user confirmation before execution.
- **Secret redaction**: API keys, tokens, and credentials are redacted before tool output reaches a cloud model or action log.
- **Non-interactive Windows installer**: Automated environments on Windows can also invoke `deploy/windows/install.ps1 -SkipService` (or set `$env:OPENJARVIS_SKIP_SERVICE = '1'`).
