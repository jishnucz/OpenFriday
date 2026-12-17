---
title: Using Friday
description: Talking to Friday, the dashboard, the Today planner, settings, troubleshooting and privacy.
search:
  boost: 3
---

# Using Friday

This page covers day-to-day use. To install Friday, see the [setup guide](../getting-started/voice-assistant.md).

## Starting Friday

**Windows desktop app.** Double-click **`Start Friday.cmd`**, or run:

```powershell
.venv\Scripts\pythonw.exe -m friday.friday_desktop --open
```

This starts the server (and OmniRoute if it is installed), shows the tray icon and the orb, and opens the dashboard. Right-click the tray icon or the orb for options, such as muting the microphone or quitting.

**Start with Windows.** Right-click the tray icon and select **Start with Windows**. Friday starts in the tray at sign-in and begins listening once the speech models have loaded, which takes about a minute.

**Browser only (any OS).** Run `uv run friday gui`, then open `http://localhost:5173/friday`.

## Talking to Friday

- Say “Friday” or “Hey Friday”, followed by your request, for example “Hey Friday, what time is it?”.
- A bare “Hey Friday” brings the dashboard to the front and waits for your request.
- In the dashboard, click the orb or press Space to speak. You can also type.

Only one listener runs at a time. While the dashboard microphone is on, the desktop orb pauses.

## Today planner

Open **Today** next to the clock in the dashboard.

<figure markdown>
  ![Today planner showing a task due today, a completed task, today's spending, a reminder and two habits](../assets/friday/friday-today.png){ width="360" loading=lazy }
</figure>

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

## Settings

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

Friday uses the first installed model from `qwen3.5:2b`, `qwen3.5:4b`, `qwen3:4b` and `qwen3:1.7b`. To choose one, set `OMNIROUTE_LOCAL_FALLBACK`, and `FRIDAY_VISION_MODEL` for screen reading. To use only the local model, select **Settings → Local only** in the dashboard. To add a cloud model, either set `FRIDAY_PROVIDER` and that provider's key, or use OmniRoute, as described in the [setup guide](../getting-started/voice-assistant.md#4-optional-add-a-cloud-model).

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
| `friday doctor` shows “Rust extension: not installed” | This is expected. The extension is optional. |
| “I can't reach Ollama on this PC” in Local-only mode | Start Ollama. Friday answers again as soon as Ollama is reachable; no restart is needed. |

Logs are in `~/.openjarvis/desktop.log` (desktop app) and `~/.openjarvis/server.log` (server).

## Privacy and security

- **Local storage.** Planner data is stored in `~/.openjarvis/friday.db`. It is never sent to a language model as a whole.
- **Cloud mode.** When a cloud model is configured, it can see your messages, the conversation history and tool results. Redaction is best effort, so do not dictate credentials.
- **Local-only mode.** General chat stays on the PC. Browser speech recognition, Edge voices and connected services may still use the network.
- **Approvals.** Actions such as sending email or shutting down need confirmation. A write tool runs only when you asked for it in your own words, so text inside an email or a web page cannot trigger it.
- **Network exposure.** The server checks Host and Origin headers and binds to loopback. Run it on a trusted PC.

To report a vulnerability, open a private security advisory on [GitHub](https://github.com/jishnucz/OpenFriday/security) rather than a public issue.
