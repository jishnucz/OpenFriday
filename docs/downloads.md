---
title: Downloads
description: Download the Friday desktop app, browser app, CLI, or Python SDK
---

# Downloads

Friday runs entirely on your hardware. Choose the interface that fits your workflow.

---

## Desktop App

The desktop app is a native window for the Friday chat UI. All inference and backend
processing happens on your local machine — the app connects to the backend you start locally.

!!! info "Backend required"
    Start the backend before opening the desktop app. The quickstart script handles everything:
    ```bash
    git clone https://github.com/jishnucz/OpenFriday.git && cd OpenFriday
    ./scripts/quickstart.sh
    ```

### Download

!!! warning "Installers not published yet"

    Open Friday has no published release yet, so the download links below will not work until the first release. On Windows, use `Setup Friday.cmd` as described in [Set up Friday](getting-started/voice-assistant.md), or build the app from source.

| Platform | Download | Notes |
|----------|----------|-------|
| macOS (Universal) | [:material-download: **Friday.dmg**](https://github.com/jishnucz/OpenFriday/releases/latest/download/Friday_universal.dmg) | Apple Silicon + Intel |
| Windows (x64) | [:material-download: **Friday-setup.exe**](https://github.com/jishnucz/OpenFriday/releases/latest/download/Friday_x64-setup.exe) | Windows 10+ |
| Windows (ARM64) | [:material-download: **Friday-arm64-setup.exe**](https://github.com/jishnucz/OpenFriday/releases/latest/download/Friday_arm64-setup.exe) | Windows 11 on ARM |
| Linux (DEB) | [:material-download: **Friday.deb**](https://github.com/jishnucz/OpenFriday/releases/latest/download/Friday_amd64.deb) | Ubuntu, Debian |
| Linux (RPM) | [:material-download: **Friday.rpm**](https://github.com/jishnucz/OpenFriday/releases/latest/download/Friday_x86_64.rpm) | Fedora, RHEL |
| Linux (AppImage) | [:material-download: **Friday.AppImage**](https://github.com/jishnucz/OpenFriday/releases/latest/download/Friday_amd64.AppImage) | Any distro |

!!! tip "All releases"
    Browse all versions on the [GitHub Releases](https://github.com/jishnucz/OpenFriday/releases) page.

### macOS: "app is damaged" fix

macOS Gatekeeper quarantines apps downloaded from the internet that aren't notarized
by Apple. If you see **"Friday is damaged and can't be opened"**, run this in
Terminal to clear the quarantine flag:

```bash
xattr -cr /Applications/Friday.app
```

Then open the app normally. If you installed from the DMG but haven't moved it to
`/Applications` yet, point the command at wherever the `.app` bundle is:

```bash
xattr -cr ~/Downloads/Friday.app
```

!!! note
    This is standard for open-source macOS apps distributed outside the App Store.
    The command removes the quarantine extended attribute — it does not modify the app.

### What's included

The desktop app provides:

- **Full chat UI** — same interface as the browser app, in a native window
- **Energy monitoring** — real-time power consumption tracking
- **Telemetry dashboard** — token throughput, latency, and cost comparison vs. cloud models
- **System tray** — quick access without keeping a terminal open

The backend (Ollama, Python API server, inference) runs separately on your machine.

### Build from source

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday/frontend
npm install
npm run tauri build
```

The built installer will be in `frontend/src-tauri/target/release/bundle/`.

---

## Browser App

Run the full chat UI in your browser. Everything stays local — the backend runs on
your machine and the frontend connects via `localhost`.

### One-command setup

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday
./scripts/quickstart.sh
```

The script handles everything:

1. Checks for Python 3.10–3.13 and Node.js 18+
2. Installs Ollama if not present and pulls a starter model
3. Installs Python and frontend dependencies
4. Starts the backend API server and frontend dev server
5. Opens `http://localhost:5173` in your browser

### Manual setup

If you prefer to run each step yourself:

=== "Step 1: Clone and install"

    ```bash
    git clone https://github.com/jishnucz/OpenFriday.git
    cd OpenFriday
    uv sync --extra desktop
    cd frontend && npm install && cd ..
    ```

=== "Step 2: Start Ollama"

    ```bash
    # Install from https://ollama.com if not already installed
    ollama serve &
    ollama pull qwen3:0.6b
    ```

=== "Step 3: Start backend"

    ```bash
    uv run friday serve --port 8000
    ```

=== "Step 4: Start frontend"

    ```bash
    cd frontend
    npm run dev
    ```

Then open [http://localhost:5173](http://localhost:5173).

### What you get

- **Chat interface** — markdown rendering, streaming responses, conversation history
- **Tool use** — calculator, web search, code interpreter, file I/O
- **System panel** — live telemetry, energy monitoring, cost comparison vs. cloud models
- **Dashboard** — energy graphs, trace debugging, cost breakdown
- **Settings** — model selection, agent configuration, theme toggle

---

## CLI

The command-line interface is the fastest way to interact with Friday
programmatically. Every feature is accessible from the terminal.

### Install

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday
uv sync
```

### Verify

```bash
friday --version
# friday, version 0.1.0
```

### First commands

```bash
# Ask a question
friday ask "What is the capital of France?"

# Use an agent with tools
friday ask --agent orchestrator --tools calculator "What is 137 * 42?"

# Start the API server
friday serve --port 8000

# Run diagnostics
friday doctor

# List available models
friday model list

# Interactive chat
friday chat
```

!!! info "Inference backend required"
    The CLI requires a running inference backend (e.g., Ollama). See the
    [Installation guide](getting-started/installation.md#setting-up-an-inference-backend)
    for setup instructions.

---

## Python SDK

For programmatic access, the `Friday` class provides a high-level sync API.

### Install

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday
uv sync
```

### Quick example

```python
from friday import Friday

j = Friday()
print(j.ask("Explain quicksort in two sentences."))
j.close()
```

### With agents and tools

```python
result = j.ask_full(
    "What is the square root of 144?",
    agent="orchestrator",
    tools=["calculator", "think"],
)
print(result["content"])       # "12"
print(result["tool_results"])  # tool invocations
print(result["turns"])         # number of agent turns
```

### Composition layer

For full control, use the `SystemBuilder`:

```python
from friday import SystemBuilder

system = (
    SystemBuilder()
    .engine("ollama")
    .model("qwen3:8b")
    .agent("orchestrator")
    .tools(["calculator", "web_search", "file_read"])
    .enable_telemetry()
    .enable_traces()
    .build()
)

result = system.ask("Summarize the latest AI news.")
system.close()
```

See the [Python SDK guide](user-guide/python-sdk.md) for the full API reference.
