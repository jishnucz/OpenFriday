<div align="center">

<img src="assets/friday-orb.webp" alt="The Friday orb moving through its states: standby, listening, thinking, using a tool and speaking" width="260">

# Open Friday

**A local-first voice assistant for Windows, built on the OpenJarvis framework.**

[![CI](https://github.com/jishnucz/OpenFriday/actions/workflows/ci.yml/badge.svg)](https://github.com/jishnucz/OpenFriday/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-green)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)](pyproject.toml)

[Features](#features) · [Installation](#installation) · [Configuration](#configuration) · [Usage](#usage) · [Development](#development) · [Security](#privacy-and-security)

<img src="assets/friday-dashboard.png" alt="The Friday dashboard in the Gold theme: the orb in the centre, a conversation transcript and a system panel" width="900">

</div>

## Overview

Open Friday is a personal assistant that you talk to. It starts with Windows, listens for the wake word “Friday”, and answers by voice and in a browser dashboard. It manages tasks, reminders, expenses, habits and notes, reads the news and the weather, and can control the PC.

Common requests, such as the time, timers, arithmetic, unit conversion and planner commands, are handled directly without a language model. Everything else goes to a local model through [Ollama](https://ollama.com), or to an optional cloud model.

All services listen on `127.0.0.1` only. Your planner data is stored in a local SQLite database.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Troubleshooting](#troubleshooting)
- [Privacy and security](#privacy-and-security)
- [Development](#development)
- [Roadmap](#roadmap)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Features

### Voice and interface

- **Wake word.** An offline “Friday” wake word. It responds to “Friday, …” or “Hey Friday”, but not to the word in ordinary speech such as “see you on Friday”.
- **Speech.**
  - Speech-to-text runs locally with faster-whisper.
  - Text-to-speech uses an Edge neural voice, or Windows SAPI when you are offline.
- **Voice ID (optional).** Enrol your voice in Settings → Your voice so that Friday ignores other speakers. The voiceprint stays on the PC.
- **Dashboard.** A full-screen dashboard at `/friday`. It shows a live transcript, a system panel, an animated WebGL orb that reflects the assistant's state, and seven colour themes.
- **Desktop app.** A tray icon and a floating orb. Saying “Hey Friday” brings the dashboard to the front.

### Productivity

- **Tasks.** Add, complete, reopen and reschedule tasks, with due dates.
- **Reminders.**
  - One-off and repeating reminders, for example “every weekday at 9 am” or “every month on the 1st”.
  - Snooze and timers.
- **Today planner.** A daily view of tasks, reminders, spending and habits.
- **Expenses.** Log an expense by voice, see totals by category, and export to CSV.
- **Habits and notes.** Habit streaks, quick notes with search, and a weekly review.
- **Meetings.** An alert before each calendar meeting. Friday opens the meeting link when you say “join the meeting”.

### Information

- Weather, news and web search.
- The time in another city, days until a date, definitions and spelling.
- Calculations and unit conversion.
- Whether a site is down, a speed test, and your public IP.
- On this day in history.

### PC and integrations

- **PC control.** Media keys, volume, brightness, open and close apps, clipboard and files. It can also describe what is on the screen.
- **Browser automation.**
- **Gmail.** Read mail and create drafts. Friday never sends mail without an explicit request.
- **Calendar.** Google Calendar through an iCal link.
- **Telegram bot.** Accepts text and voice notes and replies by voice. It is restricted to your own chat.
- **GitHub and parcels.** Reads your GitHub notifications and finds tracking numbers in your shipping emails.

### Safety

- **Redaction.** Secrets, one-time codes and card numbers are removed before text reaches a model.
- **Approval.** Actions with side effects need approval.
- **Action log.** Every action is recorded.
- **Request checks.** Requests are checked for Host and Origin, which blocks cross-site (CSRF) and DNS-rebinding attacks.

## Architecture

```
 voice / text ──> desktop app or dashboard ──> Friday server (127.0.0.1:8000)
                                                  │
                                                  ├── instant commands (no model)
                                                  ├──> OmniRoute (127.0.0.1:20128) ──> cloud models   [optional]
                                                  └──> Ollama   (127.0.0.1:11434) ──> local model and vision
```

The server tries instant commands first. Anything else goes to the cloud model when one is configured, and to the local model otherwise. If the cloud is unreachable, the local model takes over.

### Project layout

| Path | Responsibility |
|---|---|
| `src/friday/server/friday_brain.py` | Chat loop, model routing, tool registry and HTTP routes |
| `src/friday/server/friday_instant.py` | Commands answered without a model |
| `src/friday/server/assistant_tools.py` | Reminders, morning brief and the scheduler |
| `src/friday/server/life_tools.py` | Tasks, expenses, habits, notes, meetings, parcels and GitHub |
| `src/friday/server/friday_safety.py` | SQLite storage, action log and redaction |
| `src/friday/friday_desktop.py` | Desktop app: tray, orb and wake-word listener |
| `src/friday/friday_voice.py`, `voice_id.py` | Text-to-speech and speaker verification |
| `frontend/src/pages/FridayPage.tsx` | Dashboard (React and TypeScript) |
| `src/friday/` (other packages) | The OpenJarvis framework: agents, engines, memory, skills and evals |

## Requirements

| Component | Version | Notes |
|---|---|---|
| Operating system | Windows 10 or 11 | The server, CLI and dashboard also run on macOS and Linux. The desktop app and PC control need Windows. |
| Python | 3.11 – 3.13 | |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | latest | Python package manager |
| [Node.js](https://nodejs.org) | 22.22 or newer, with npm 10.9 or newer | Dashboard and OmniRoute. The current Node.js 22 LTS meets both. |
| [Ollama](https://ollama.com/download) | latest | Local model. Recommended. |
| [Rust](https://rustup.rs) | stable | Optional. Only needed for the native extension. |
| Microphone | | Required for voice |

## Installation

### Windows (recommended)

1. Install the current Node.js 22 LTS and Ollama.
2. Double-click **`Setup Friday.cmd`**. It installs the Python and Node dependencies. If Ollama has no compatible model, it also downloads the default model. If the installed Node.js is older than 22.22, setup stops before installing the dashboard and says which version to install.
3. Double-click **`Start Friday.cmd`**.

### Manual installation

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday
uv sync --extra desktop --extra voice --extra friday-desktop --extra browser --group desktop-native
cd frontend && npm install && cd ..
```

If Rust is not installed, leave out `--group desktop-native`. Everything still works, slightly more slowly.

For an unattended setup checklist, see [docs/getting-started/voice-assistant.md](docs/getting-started/voice-assistant.md).

## Configuration

### Local model (Ollama)

```bash
ollama pull qwen3.5:2b
ollama run qwen3.5:2b "Say hi in five words"
```

Friday looks for these models in order and uses the first one installed:

1. `qwen3.5:2b`
2. `qwen3.5:4b`
3. `qwen3:4b`
4. `qwen3:1.7b`

To use a specific model, set `OMNIROUTE_LOCAL_FALLBACK`, and `FRIDAY_VISION_MODEL` for screen reading.

To use only the local model, select **Settings → Local only** in the dashboard and skip the cloud steps below.

### Cloud models (optional)

Without a cloud model, Friday answers with the local Ollama model. A cloud model is faster and stronger. There are two ways to add one.

**One provider, directly.** Add two lines to the [settings file](#settings-file) and restart Friday:

```ini
FRIDAY_PROVIDER=gemini
GEMINI_API_KEY=your-key
```

| `FRIDAY_PROVIDER` | Key name | Default model |
|---|---|---|
| `gemini` | `GEMINI_API_KEY` ([Google AI Studio](https://aistudio.google.com/apikey)) | `gemini-3.8-flash` |
| `openai` | `OPENAI_API_KEY` | `gpt-6-luna` |
| `claude` | `ANTHROPIC_API_KEY` | `claude-haiku-5-5` |
| `glm` | `ZAI_API_KEY` ([Z.ai](https://z.ai)) | `glm-5.3-flash` |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| `openrouter` | `OPENROUTER_API_KEY` | `nvidia/nemotron-3.5-lightning:free` |
| `nvidia` | `NVIDIA_API_KEY` | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| `custom` | `FRIDAY_API_KEY`, plus `FRIDAY_API_BASE=https://.../v1` | set `FRIDAY_BRAIN_MODEL` |

`custom` covers any other OpenAI-compatible service, such as Groq, Mistral or LM Studio. `FRIDAY_BRAIN_MODEL` picks a different model from your provider. If the provider fails or the key is missing, Friday answers with the local Ollama model and logs the reason in `server.log`.

**Several providers with failover, through OmniRoute.** [OmniRoute](https://github.com/cheaper-inference/OmniRoute) is a local OpenAI-compatible gateway that falls back between providers. It is used when `FRIDAY_PROVIDER` is not set.

1. **Get one or both API keys.** Both providers offer free, rate-limited tiers.
   - NVIDIA: at [build.nvidia.com](https://build.nvidia.com), open a Nemotron model and choose **Get API Key**. The key starts with `nvapi-`.
   - OpenRouter: at [openrouter.ai](https://openrouter.ai), go to **Keys → Create Key**. The key starts with `sk-or-`. Models ending in `:free` are free.
2. **Install and start OmniRoute.**

   ```bash
   npm install -g omniroute
   omniroute --no-open
   ```

   On Windows, set `OMNIROUTE_SERVER_HOST=127.0.0.1` so that it listens locally only. The desktop app sets this for you.
3. **Add your keys.** Open http://127.0.0.1:20128 and add your providers and keys.
4. **Create the model group.** Create a combo named **`friday-free`** containing the models in order of preference. To use a different name, set `OMNIROUTE_MODELS`.
5. **Fix the storage key.** Set a fixed `STORAGE_ENCRYPTION_KEY` in `~/.omniroute/.env`. Without it, the saved provider keys cannot be read after a restart.

### Settings file

Friday reads `~/.openjarvis/cloud-keys.env` (on Windows, `C:\Users\<you>\.openjarvis\cloud-keys.env`) at start-up. The file is outside the repository and its values are never logged.

```ini
# Cloud models (optional): a provider directly, or keys for OmniRoute
# FRIDAY_PROVIDER=gemini
# GEMINI_API_KEY=
NVIDIA_API_KEY=
OPENROUTER_API_KEY=

# Personalisation
FRIDAY_CREATOR=YourName          # used on this PC only, never sent to a cloud model
FRIDAY_HOME_CITY=
FRIDAY_CURRENCY=₹

# Integrations (all optional)
TELEGRAM_BOT_TOKEN=
GMAIL_ADDRESS=
GMAIL_APP_PASSWORD=              # a Google app password, not your account password
GOOGLE_CALENDAR_ICS=             # Calendar settings → "Secret address in iCal format"
FRIDAY_GITHUB_TOKEN=             # needs the "notifications" scope

# Tuning
FRIDAY_MEETING_ALERT_MIN=5
# FRIDAY_STT_HOTWORDS=Anjali, Kochi   # names the desktop voice often mishears
# OMNIROUTE_LOCAL_FALLBACK=qwen3.5:2b
```

When you use cloud models, set the default model in `~/.openjarvis/config.toml`:

```toml
[intelligence]
default_model = "friday-free"
```

## Usage

### Desktop app (Windows)

```powershell
.venv\Scripts\pythonw.exe -m friday.friday_desktop --open
```

Or double-click **`Start Friday.cmd`**. This does the following:

- starts the server, and OmniRoute if it is installed;
- shows the tray icon and the orb;
- opens the dashboard.

Right-click the tray icon or the orb for options, such as muting the microphone or quitting.

**Start with Windows.** Right-click the tray icon and select **Start with Windows**. Friday starts in the tray at sign-in and begins listening once the speech models have loaded, which takes about a minute.

### Browser only (any OS)

```bash
uv run friday gui
```

Then open http://localhost:5173/friday.

### Talking to Friday

- Say “Friday” or “Hey Friday”, followed by your request, for example “Hey Friday, what time is it?”.
- A bare “Hey Friday” brings the dashboard to the front and waits for your request.
- In the dashboard, click the orb or press Space to speak. You can also type.

Only one listener runs at a time. While the dashboard microphone is on, the desktop orb pauses.

### Today planner

Open **Today** next to the clock in the dashboard.

<img src="assets/friday-today.png" width="360" alt="Today planner showing a task due today, a completed task, today's spending, a reminder and two habits">

| Goal | Example |
|---|---|
| Add a task | “Add task submit report due Friday” |
| Plan the day | “Plan my day” |
| Reschedule | “Move task 1 to tomorrow” |
| Complete or reopen | “Complete task 1”, “Reopen task 1” |
| Set a reminder | “Remind me to call home tomorrow at 8 am” |
| Set a repeating reminder | “Remind me to pay rent every month on the 1st at 10 am” |
| Snooze | “Snooze for 10 minutes” |
| Weekly review | “How was my week?” |

A due date can be “today”, “tomorrow”, a weekday, a calendar date such as “5 March” or “the 5th of March”, or an ISO date such as “2027-03-05”. A date without a year means its next occurrence. Friday refuses dates that do not exist, such as 31 February or 29 February 2027, and leaves the task unchanged. A date in the past is accepted only when you say it explicitly, such as “yesterday” or a date with its year, so a task is never backdated by accident.

Ask “What can you do?” for the full list of commands.

### Framework CLI

The OpenJarvis framework is available through the `friday` command:

```bash
uv run friday                     # chat in the terminal
uv run friday ask "Summarize this repo"
uv run friday doctor              # check the installation
```

`friday doctor` reports an inference engine as reachable only when a model server answers at the address set in `~/.openjarvis/config.toml`. Friday's own server is never mistaken for one.

The [docs/](docs/) folder covers presets, skills, memory, agents and evals.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| Friday does not react to the wake word | Check whether the dashboard microphone is on, since it pauses the orb. Then check that the right microphone is selected. `~/.openjarvis/desktop.log` should show `Listening on …`. |
| “Network error” in the dashboard | Use the port printed by `friday gui`, or try `http://127.0.0.1:5173/friday`. |
| Empty replies from a cloud model | Leave `OMNIROUTE_REASONING` unset. |
| Provider keys lost after a restart | Set `STORAGE_ENCRYPTION_KEY` in `~/.omniroute/.env` and enter the keys again. |
| The first local reply is slow | The model is loading into memory. Later replies are faster. |
| `friday gui` fails after an update | Close any `friday chat` window, then run `uv sync`. |
| Setup stops with “the HUD needs Node.js 22.22 or newer” | Install the current Node.js 22 LTS from [nodejs.org](https://nodejs.org), then run `Setup Friday.cmd` again. |
| `friday doctor` shows “Rust extension: not installed” | This is expected. The extension is optional; see [Manual installation](#manual-installation). |
| “I can't reach Ollama on this PC” in Local-only mode | Start Ollama. Friday answers again as soon as Ollama is reachable; no restart is needed. |

Logs are in `~/.openjarvis/desktop.log` (desktop app) and `~/.openjarvis/server.log` (server).

## Privacy and security

- **Local storage.** Planner data is stored in `~/.openjarvis/friday.db`. It is never sent to a language model as a whole.
- **Cloud mode.** When a cloud model is configured, it can see your messages, the conversation history and tool results. Redaction is best effort, so do not dictate credentials.
- **Local-only mode.** General chat stays on the PC. Browser speech recognition, Edge voices and connected services may still use the network.
- **Approvals.** Actions such as sending email or shutting down need confirmation. A write tool runs only when you asked for it in your own words, so text inside an email or a web page cannot trigger it.
- **Network exposure.** The server checks Host and Origin headers and binds to loopback. Run it on a trusted PC.

The full assessment is in [SECURITY-ASSESSMENT.md](SECURITY-ASSESSMENT.md). To report a vulnerability, follow [SECURITY.md](SECURITY.md) rather than opening a public issue.

## Development

### Setup and tests

```bash
uv sync --extra dev

# Friday tests
uv run pytest tests/server tests/test_friday_echo.py tests/test_voice_id.py -q

# Lint and format (the same checks as CI)
uv run ruff check src/ tests/
uv run ruff format --check src/ tests/

# Dashboard
cd frontend
npm test
npx tsc -b
```

Self-checks:

```bash
uv run python -m friday.server.assistant_tools
uv run python -m friday.friday_desktop --check
```

Continuous integration runs on Ubuntu and Windows (Python 3.11 – 3.13). It runs:

- the Python tests (minimum coverage 60%);
- linting;
- a dependency advisory audit;
- the frontend build and tests;
- the shell installer tests.

### Code standards

- **Formatting.** Code is formatted and linted with [Ruff](https://docs.astral.sh/ruff/), using rules `E`, `F`, `I` and `W` and a line length of 88. A pre-commit hook is provided in `.pre-commit-config.yaml`.
- **New tool modules.** A tool module exposes `TOOLS`, `NAMES`, `run(name, args, said)` and `execute(action, args)`, and is registered in `friday_brain._modules()`.
- **Write tools.** Every tool that changes data or acts on the PC must be gated with `_asked(said, pattern)`, so that it runs only when the user asked for it.
- **Tests.** New behaviour comes with a test in `tests/server/`. Tests must not call the network or a model; patch the shared HTTP clients instead.
- **Secrets.** Never commit secrets. Keys belong in `~/.openjarvis/cloud-keys.env`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the pull request process.

## Roadmap

- One-click Windows installer
- Desktop app for macOS and Linux
- Custom wake words from the settings panel
- More providers in the default OmniRoute model group

## Acknowledgements

Open Friday is a derivative work of two open-source projects:

- **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis).** The local-first personal AI framework from Stanford's [Hazy Research](https://hazyresearch.stanford.edu/) and [Scaling Intelligence Lab](https://scalingintelligence.stanford.edu/). It provides the engine layer, agents, tools, memory, skills, connectors, the eval suite, the Rust security crates, the CLI and the base user interface.
  - Authors: Jon Saad-Falcon, Avanika Narayan, Robby Manihani, Tanvir Bhathal, Herumb Shandilya, Hakki Orhun Akengin, Gabriel Bo, Andrew Park, Matthew Hart, Caia Costello, Chuan Li, Christopher Ré and Azalia Mirhoseini.
- **[Open Ultron](https://github.com/codeWithNitish01/OpenUltron)** by Nitish. It provides the voice assistant layer: the desktop orb and tray app, the wake word, the dashboard, the OmniRoute engine and the assistant tools.

Open Friday adds:

- the Friday voice and wake word;
- the planner (tasks, repeating reminders, expenses, habits and notes);
- meeting alerts;
- instant commands;
- voice ID.

Voice ID uses the [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 model trained on VoxCeleb ([model card](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM), CC BY 4.0).

Attribution notices are kept in [NOTICE](NOTICE). If you use the framework in research, please cite the OpenJarvis paper:

```bibtex
@misc{saadfalcon2026openjarvispersonalaipersonal,
      title={OpenJarvis: Personal AI, On Personal Devices},
      author={Jon Saad-Falcon and Avanika Narayan and Robby Manihani and Tanvir Bhathal and Herumb Shandilya and Hakki Orhun Akengin and Gabriel Bo and Andrew Park and Matthew Hart and Caia Costello and Chuan Li and Christopher Ré and Azalia Mirhoseini},
      year={2026},
      eprint={2605.17172},
      archivePrefix={arXiv},
      primaryClass={cs.LG},
      url={https://arxiv.org/abs/2605.17172},
}
```

Open Friday is an independent project. It is not affiliated with or endorsed by the OpenJarvis authors, the Open Ultron author, NVIDIA, OpenRouter or OmniRoute.

## License

Licensed under the [Apache License 2.0](LICENSE).
