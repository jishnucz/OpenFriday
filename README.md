<div align="center">

<img src="assets/friday-orb.webp" alt="Friday's gold neural orb moving through its states: standby, listening, thinking, using a tool and speaking" width="300">

# Open Friday

### Your own J.A.R.V.I.S. Say “Hey Friday” and it answers.

It starts with Windows, wakes on your voice, opens its holographic dashboard and runs your day:<br>
tasks, reminders, money, habits, news, mail and your PC.<br>
**56 everyday commands answer instantly with no AI model at all**, and the rest run on free cloud models or fully offline with Ollama.

[![License](https://img.shields.io/badge/license-Apache%202.0-green)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)](pyproject.toml)
[![Local-first](https://img.shields.io/badge/local--first-127.0.0.1%20only-red)](#privacy-and-security)
[![Based on Open Ultron](https://img.shields.io/badge/based%20on-Open%20Ultron-b00000)](https://github.com/codeWithNitish01/OpenUltron)
[![Built on OpenJarvis](https://img.shields.io/badge/built%20on-OpenJarvis%20(Stanford)-8c1515)](https://github.com/open-jarvis/OpenJarvis)

[Quick start](#1-install) · [Free API keys](#3-free-nvidia-nemotron-api-key) · [Local LLM](#2-local-llm-ollama) · [Privacy](#privacy-and-security) · [Credits](#credits-openjarvis)

<img src="assets/friday-dashboard.png" alt="The Friday dashboard in the gold theme: the glowing neural orb in the centre, a transcript where Friday plans the day, works out 15% of 2400 and gives the time in London, and a system panel" width="900">

<sub>The holographic dashboard in the Gold theme. Pick from seven colours in Settings → Theme. Every answer shown is real, from a fresh install with demo data.</sub>

</div>

> **Standing on the shoulders of giants.** Open Friday is built on **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis)**, the local-first personal AI framework by **Jon Saad-Falcon, Avanika Narayan and the team at Stanford's [Hazy Research](https://hazyresearch.stanford.edu/) and [Scaling Intelligence Lab](https://scalingintelligence.stanford.edu/)** ([paper](https://arxiv.org/abs/2605.17172) · [project site](https://openjarvis.stanford.edu/)). All of the agent, memory, skills and eval machinery is theirs. The voice assistant on top comes from **[Open Ultron](https://github.com/codeWithNitish01/OpenUltron)** by Nitish; Open Friday adds its own voice, offline commands and daily planner. Please go star **[their repo](https://github.com/open-jarvis/OpenJarvis)** too. Full credits [below](#credits-openjarvis).

---

## Try the Today planner

Start Friday and open **Today** beside the clock at `/friday`. The planner reads Friday’s local SQLite database. You can type commands with the microphone off. The date and reminder times use the PC’s local time.

| What you want | Say or type |
|---|---|
| Capture work | “Add task submit report due Friday” |
| Hear what needs attention | “Plan my day” |
| Make room in the schedule | “Move task 1 to tomorrow” |
| Finish a task or undo completion | “Complete task 1” or “Reopen task 1” |
| Set an alert | “Remind me to stretch in 20 minutes” or “Remind me to call home tomorrow at 8 am” |
| Set a recurring alert | “Remind me to pay rent every month on the 1st at 10 am” |
| Delay the latest alert | “Snooze for 10 minutes” |
| Review your week | “How was my week?” |

Use the task number shown in the planner. **Due** includes overdue tasks. **All open** includes future and undated work. **Done today** lets you reopen a completed task. The planner also shows pending reminders, today’s spending and habits you can check off. A task due date is separate from a timed reminder. The spoken plan covers local records. Ask about your calendar separately.

<img src="assets/friday-today.png" width="360" alt="Today planner in the gold theme: one task due today, one completed, ₹570 spent today, a stretch reminder at 22:12 and reading and workout habits checked off">

## Why Open Friday

| | [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) | [Open Ultron](https://github.com/codeWithNitish01/OpenUltron) | **Open Friday** |
|---|---|---|---|
| Agents, skills, memory, evals | ✓ | ✓ | ✓ (inherited, with upstream fixes through Dec 2026) |
| Wake word, desktop orb, holographic HUD | n/a (framework) | ✓ | ✓, and “Hey Friday” brings the dashboard up |
| Assistant tools | n/a | 45 | **65**, and 51 of them work with no internet |
| Instant commands (no model call) | n/a | 15 | **56** |
| Tasks, habits, expenses, notes, Today planner | n/a | n/a | ✓ |
| Starts with Windows, always listening | n/a | tray option | tray option, ready about a minute after sign-in |

**Measured on a mid-range Windows laptop** running Ollama `qwen3.5:4b` locally:

| Ask | Reply time |
|---|---|
| “What time is it”, “15% of 2400”, “5 km in miles”, “days until Christmas”, “my tasks” | under 0.1 s |
| “Time in London”, “define serendipity”, “is Google down”, weather | 0.3 – 2 s |
| “What’s today’s news”, “search the web for the latest iPhone” | 3.5 – 8 s |

Your numbers depend on your hardware and on whether a cloud model is configured.

## Features

- 🔐 **Voice ID.** Enroll in Settings → Your voice to help filter background voices. The voiceprint is stored locally. Recognition can make mistakes, so protect access to the PC and review sensitive actions.
- 🎙️ **Hands-free voice.** Offline "Friday" wake word + faster-whisper speech-to-text, a natural female voice (Edge neural TTS, or fully offline SAPI).
- 🔴 **Floating orb + holographic HUD.** An always-on-top neural orb on your desktop, and a full-screen sci-fi HUD with live transcript at `/friday`.
- 🧠 **A neural orb that shows its work.** The HUD's core is a live WebGL2 dust cloud: it ripples as you talk, folds tighter the harder Friday thinks, spins two rings while a tool runs and pulses as it speaks. Open `/friday?orbdemo` to tour every state; Settings → Core switches back to the classic sphere.
- ⚡ **Direct commands.** Time, weather, media, brightness, tasks, expenses, habits, timers, maths, unit conversion and common reminders can skip the language model. Response times depend on hardware and speech settings.
- 🆓 **Free cloud brain.** NVIDIA Nemotron + OpenRouter `:free` models through [OmniRoute](https://github.com/cheaper-inference/OmniRoute), with automatic fallback between them.
- 🏠 **Local chat.** Choose Local only in the HUD for direct commands and Ollama chat. In cloud-first mode, if the gateway fails before answering, Friday can continue the turn with Ollama and compatible tools. Mail, online calendars, web search and other network integrations still require connectivity.
- 🧰 **Real tools.** Weather, web search, reminders + morning brief, Google Calendar, Gmail (read + draft), memory, files, clipboard, media keys, open/close apps, browser automation, "what's on my screen".
- ✅ **Tasks, repeating reminders and snooze.** "Add task pay rent due tomorrow", "show my tasks today", "complete task 2", "remind me to stretch every weekday at 9 am", "snooze for 10 minutes". These work offline with no model call (from YURI).
- 📅 **Meeting alerts + join.** Friday speaks up 5 minutes before each calendar meeting and opens its Meet/Zoom/Teams link when you say "join the meeting".
- 💸 **Voice expense tracker.** "I spent 120 rupees on coffee" is saved on your PC with a category; "how much did I spend this week?" gives totals by category; "delete the last expense" fixes mistakes.
- 🗓️ **Monthly bills and rent.** "Remind me to pay rent every month on the 1st at 10 am" (the 31st becomes the last day in short months).
- 📝 **Quick notes and a weekly review.** "Take a note that the lab moved to room 204", "search my notes for lab", "how was my week?" (tasks finished, spending, streaks, reminders ahead). "Export my expenses to Excel" saves a CSV in Documents\Friday.
- ⏱️ **Timers, quick maths and unit conversion.** "Set a timer for 10 minutes", "what's 15% of 2,000?", "convert 5 km to miles", "100 fahrenheit in celsius". Not sure what to say? Ask "what can you do?" Answered instantly with no model call; a timer rings and speaks like a reminder.
- 🌍 **Handy everyday answers.** "What time is it in London?", "how many days until Christmas?", "flip a coin", "roll two dice", "how do you spell necessary", "what does ephemeral mean", "is YouTube down?", "run a speed test", "what's my IP", "how long is left on my timer", "cancel the timer", "on this day in history". All instant, no model call. These are the everyday skills of OpenVoiceOS and Leon, built in.
- 🔥 **Habit streaks.** "Log my workout", "I did my reading today", "how are my streaks?" Current and best streak for each habit.
- 📦 **Package tracking and GitHub.** "Where are my packages?" reads recent shipping emails (read-only); "any GitHub notifications?" (from YURI).
- 📱 **Telegram bot.** Text or voice notes in, voice replies out, locked to your own chat.
- 🛡️ **Safety built in.** Secret/OTP/card redaction before anything reaches a model, approval gates on side effects, an action log, CSRF + DNS-rebinding protection.
- 🧪 **The whole OpenJarvis framework.** Agents, skills, presets, memory backends, evals and the learning loop are all still here via the `friday` CLI.

---

## How it fits together

```
 you ──voice──▶ orb / HUD ──▶ Friday server (127.0.0.1:8000)
                                   │
                                   ├──▶ OmniRoute (127.0.0.1:20128) ──▶ NVIDIA Nemotron (free)
                                   │                                 └─▶ OpenRouter :free models
                                   └──▶ Ollama (127.0.0.1:11434) ── local fallback + vision
```

Everything listens on `127.0.0.1` only. Nothing is reachable from your network.

---

## Requirements

| | |
|---|---|
| OS | Windows 10/11 for the desktop orb and PC control. The server, CLI and HUD also run on macOS/Linux. |
| Python | 3.11 – 3.13 |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Python package manager |
| [Node.js](https://nodejs.org) 22+ | HUD frontend + OmniRoute |
| [Ollama](https://ollama.com/download) | Local models (optional but recommended) |
| [Rust](https://rustup.rs) | Only for the native extension (`--group desktop-native`) |
| A microphone | For voice |

---

## 1. Install

**Windows setup** — Install Node.js and, for local chat, Ollama. Double-click **`Setup Friday.cmd`** to install dependencies. Setup reuses a compatible installed Ollama model and downloads the default if needed. Then double-click **`Start Friday.cmd`**. For a manual install, follow the steps below.

> For a non-interactive / agent-driven PC voice-assistant setup checklist, see [`docs/getting-started/voice-assistant.md`](docs/getting-started/voice-assistant.md).

```bash
git clone https://github.com/jishnucz/OpenFriday.git
cd OpenFriday
uv sync --extra desktop --extra voice --extra friday-desktop --extra browser --group desktop-native
cd frontend && npm install && cd ..
```

Drop `--group desktop-native` if you do not have Rust installed; everything still works, a little slower.

---

## 2. Local LLM (Ollama)

1. Install Ollama from [ollama.com/download](https://ollama.com/download) and start it.
2. If you don’t have a compatible local model, pull the default with

   ```bash
   ollama pull qwen3.5:2b
   ```

3. Check the model you installed. For the default, run

   ```bash
   ollama run qwen3.5:2b "Say hi in five words"
   ```

Already have a model? Friday checks the local Ollama catalog for `qwen3.5:2b`, `qwen3.5:4b`, `qwen3:4b` and `qwen3:1.7b`, in that order. Screen reading checks the two Qwen 3.5 variants. Set `OMNIROUTE_LOCAL_FALLBACK` or `FRIDAY_VISION_MODEL` in step 5 to pin a specific model.

**Local chat** — You can skip steps 3 and 4. Select **Settings → Local only** in the HUD. The first reply can take longer while Ollama loads the model. Speech recognition, text-to-speech and connected services have separate settings.

---

## 3. Free NVIDIA Nemotron API key

NVIDIA hosts Nemotron models for free (rate-limited) on its developer API.

1. Go to **[build.nvidia.com](https://build.nvidia.com)** and sign in or create a free NVIDIA Developer account.
2. Search for **Nemotron** and open a model page.
3. Click **Get API Key** (sometimes shown as *Generate API Key*) and copy the key. It starts with `nvapi-`.
4. Keep it somewhere safe. You will paste it into OmniRoute in the next step, and optionally into `cloud-keys.env`.

**Optional second provider: OpenRouter.** Sign in at [openrouter.ai](https://openrouter.ai), open **Keys** → **Create Key** (starts with `sk-or-`). Models whose name ends in `:free` cost nothing. Having two providers means one being rate-limited does not stop Friday.

> Free tiers change. If a model disappears, pick another free one in OmniRoute; no code changes needed.

---

## 4. OmniRoute (free model router)

OmniRoute is an optional local OpenAI-compatible gateway. In cloud-first mode Friday sends general chat to this gateway, which tries your configured providers in order.

1. Install and start it:

   ```bash
   npm install -g omniroute
   omniroute --no-open
   ```

   On Windows, set `OMNIROUTE_SERVER_HOST=127.0.0.1` first so it only listens locally (the desktop app does this for you).

2. Open the dashboard at **http://127.0.0.1:20128**.
3. Under providers, add **NVIDIA** with your `nvapi-…` key, and **OpenRouter** with your `sk-or-…` key if you have one.
4. Create a **combo** named exactly **`friday-free`** and add models in this order:
   1. an NVIDIA Nemotron model (fast "lightning"/"nano" variants first, bigger ones second)
   2. one or two OpenRouter `:free` models
5. Keep client API-key auth **off** for local use. Friday calls OmniRoute from the same machine without a key.

> **Keep OmniRoute's storage key stable.** OmniRoute encrypts saved provider keys. Put a fixed `STORAGE_ENCRYPTION_KEY` in `~/.omniroute/.env` (any long random string, e.g. `openssl rand -hex 32`). Without it, your saved keys become unreadable after a restart.

Using a different combo name? Set `OMNIROUTE_MODELS=<name>`.

---

## 5. Your keys file

Create `~/.openjarvis/cloud-keys.env` (on Windows: `C:\Users\<you>\.openjarvis\cloud-keys.env`). The desktop app loads it at start and never logs the values. It lives outside the repo, so it can never be committed.

```ini
# Required for the cloud brain (also stored in OmniRoute)
NVIDIA_API_KEY=nvapi-xxxxxxxx
OPENROUTER_API_KEY=sk-or-xxxxxxxx

# Optional: your name. Swapped in on THIS PC only, never sent to a cloud model.
FRIDAY_CREATOR=YourName

# Optional: Telegram bot (get a token from @BotFather)
TELEGRAM_BOT_TOKEN=

# Optional: Gmail read + draft (use a Google "App password", not your real password)
GMAIL_ADDRESS=
GMAIL_APP_PASSWORD=

# Optional: Google Calendar secret iCal URL (Calendar settings → "Secret address in iCal format")
GOOGLE_CALENDAR_ICS=

# Optional: GitHub notifications (a token with the "notifications" scope)
FRIDAY_GITHUB_TOKEN=

# Optional tuning
FRIDAY_HOME_CITY=
FRIDAY_CURRENCY=₹
FRIDAY_MEETING_ALERT_MIN=5
# Leave unset to detect installed models
# OMNIROUTE_LOCAL_FALLBACK=qwen3.5:2b
```

Then set the model in `~/.openjarvis/config.toml`:

```toml
[intelligence]
default_model = "friday-free"
```

---

## 6. Run it

**Windows (desktop app with the orb):**

```powershell
.venv\Scripts\pythonw.exe -m friday.friday_desktop --open
```

or double-click **`Start Friday.cmd`**. This starts the Friday server and, if installed, OmniRoute in the background, shows the tray icon and floating orb, and opens the HUD. Right-click the orb or tray icon for options (mute mic, private offline voice, quit).

**Always on, like J.A.R.V.I.S.:** right-click the tray icon and tick **Start with Windows**. After you sign in, Friday starts quietly in the tray. It listens after about a minute, while the speech models load. Then say "Hi Friday" and it answers "Yes, sir?", or say "Hi Friday, what time is it?" in one go. Ollama's installer already starts Ollama with Windows.

**Any OS (server + HUD in the browser):**

```bash
uv run friday gui
```

Then open **http://localhost:5173/friday**.

**Talk to it:** say **"Friday"**, then your question. Or click the core in the HUD.

> Only one listener runs at a time. While the HUD's mic is on, the floating orb pauses itself so you are not answered twice. Turn the HUD mic off (or close it) and the orb resumes within ~8 seconds.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Orb doesn't react to "Friday" | A HUD tab is listening (see the note above), or the wrong mic is picked. Check `~/.openjarvis/desktop.log` for `Listening on …` and `Wake check:` lines. |
| "Network error" opening the HUD | Use the port printed by `friday gui`. Try `http://127.0.0.1:5173/friday` if localhost fails. |
| Empty replies from Nemotron | Leave `OMNIROUTE_REASONING` unset (default `none`). Reasoning mode spends the whole reply on hidden thinking. |
| Provider keys "expired" after restart | Set a fixed `STORAGE_ENCRYPTION_KEY` in `~/.omniroute/.env` and re-enter the keys once. |
| Slow first local reply | Normal: the model loads into memory once (10–20 s), then stays warm. |
| `friday gui` won't start after an update | Close any open `friday chat` window (it locks `friday.exe`) and run `uv sync` again. |

Logs: `~/.openjarvis/desktop.log` (orb) and `~/.openjarvis/server.log` (server).

---

## Privacy and security

- **Planner storage** lives in `~/.openjarvis/friday.db` by default. Local edits are logged in the activity log. The planner does not send its snapshot to a language model.
- **Cloud-first chat** can share messages, conversation history and tool results with the configured provider. Secret filtering is best effort. Avoid dictating credentials.
- **Local only** sends general HUD chat to Ollama on this PC. Switching chat modes starts a new model history. Browser speech recognition, Edge voices, Telegram, linked services and network tools can still use external services.
- **Approvals** apply to actions such as sending email or shutting down. Direct planner edits take effect immediately.
- **Friday routes** check Host and Origin headers. Keep the server bound to loopback on a trusted PC.

Full write-up: [SECURITY-ASSESSMENT.md](SECURITY-ASSESSMENT.md). Found a vulnerability? Please open a private security advisory on GitHub instead of a public issue.

---

## The framework underneath

Everything from OpenJarvis is still available through the `friday` CLI:

```bash
uv run friday                     # chat in the terminal
uv run friday init --preset deep-research --force
uv run friday ask "Summarize this repo"
uv run friday doctor              # check your setup
```

Presets (`morning-digest-*`, `deep-research`, `code-assistant`, `scheduled-monitor`, `chat-simple`), skills, memory, agents and evals are documented in [`docs/`](docs/).

## Contributing

```bash
uv sync --extra dev
uv run pytest tests/ -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Good first contributions: new wake-word variants, more instant commands, macOS/Linux support for the desktop orb, translations, new voices.

## Roadmap

- [ ] One-click Windows installer
- [ ] macOS + Linux desktop orb
- [ ] Custom wake words from the settings drawer
- [ ] Friday logo and artwork (the image assets still carry upstream branding)
- [ ] More free providers in the default OmniRoute combo

## FAQ

**Is it really free?** Yes. NVIDIA and OpenRouter both offer free, rate-limited tiers, and Ollama is free and fully local. You never need a credit card to run Friday.

**Does it need a GPU?** No. Speech-to-text runs on the CPU. A 4 GB GPU makes the local fallback model faster; without one, Ollama runs on the CPU.

**Is my voice sent to the cloud?** No. The wake word and speech-to-text run locally. Only the text of your question goes to the cloud model, and only if you configured one.

**Why "Friday"?** After F.R.I.D.A.Y., the assistant who took over from J.A.R.V.I.S. Because Friday is also a weekday, the wake word only counts at the start of what you say or after "hey" / "ok": "Friday, what's the time?" wakes it, "see you on Friday" doesn't.



---

## Credits: OpenJarvis

Open Friday would not exist without **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis)**, created and owned by the **[open-jarvis](https://github.com/open-jarvis)** organization and developed at Stanford's **[Hazy Research](https://hazyresearch.stanford.edu/)** and **[Scaling Intelligence Lab](https://scalingintelligence.stanford.edu/)** ([Stanford SAIL](https://ai.stanford.edu/)), as part of the [Intelligence Per Watt](https://www.intelligence-per-watt.ai/) research initiative.

**OpenJarvis authors:** Jon Saad-Falcon, Avanika Narayan, Robby Manihani, Tanvir Bhathal, Herumb Shandilya, Hakki Orhun Akengin, Gabriel Bo, Andrew Park, Matthew Hart, Caia Costello, Chuan Li, Christopher Ré and Azalia Mirhoseini.

**What comes from OpenJarvis:** the framework itself: the engine layer (Ollama, vLLM, cloud engines), agents, tools and registries, memory and storage backends, skills, connectors, channels, presets, the eval suite, the learning loop, the Rust security crates, the CLI and the base web/desktop UI.

**What [Open Ultron](https://github.com/codeWithNitish01/OpenUltron) (by Nitish) added:** the voice assistant layer: desktop orb and tray app, offline wake word, the holographic HUD, the OmniRoute free-model engine with local fallback, the assistant brain and its tools (PC, browser, desktop control, reminders, calendar, Gmail, screen reading), the Ultron voice, Telegram voice notes, secret redaction for assistant tool output, and telemetry removal.

**What Open Friday adds:** the name (package, CLI, environment variables), a weekday-safe "Friday" wake word, a clean, natural female voice in place of Ultron's metallic one (`FRIDAY_FX=1` brings the effect back), YURI's tasks, repeating reminders, snooze, package tracking and GitHub notifications, plus new meeting alerts and join, a voice expense tracker and habit streaks, with offline phrases for all of them.

Open Friday is a derivative work used under the [Apache License 2.0](LICENSE); the original copyright notice is kept and attribution is in [NOTICE](NOTICE). Project site: [openjarvis.stanford.edu](https://openjarvis.stanford.edu/). If you use the framework in research, please cite the original paper:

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

Voice ID uses the [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 speaker model trained on VoxCeleb ([model](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM), CC BY 4.0), run locally with onnxruntime.

Friday is an independent project and is not affiliated with or endorsed by the OpenJarvis authors, the Open Ultron author, NVIDIA, OpenRouter or OmniRoute.

## License

[Apache 2.0](LICENSE)
