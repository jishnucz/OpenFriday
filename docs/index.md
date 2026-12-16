---
title: Open Friday
description: A local-first voice assistant for Windows, built on the OpenJarvis framework.
search:
  boost: 2
hide:
  - navigation
  - toc
---

<div class="friday-hero" markdown>

<img src="assets/friday/friday-orb.webp" alt="The Friday orb moving through its states: standby, listening, thinking, using a tool and speaking" width="200">

# Open Friday

<p class="hero-tagline">A local-first voice assistant for Windows, built on the OpenJarvis framework.</p>

[Get started](getting-started/voice-assistant.md){ .md-button .md-button--primary }
[Using Friday](friday/usage.md){ .md-button }
[View on GitHub](https://github.com/jishnucz/OpenFriday){ .md-button }

</div>

<figure markdown>
  ![The Friday dashboard in the Gold theme: the orb in the centre, a conversation transcript and a system panel](assets/friday/friday-dashboard.png){ loading=lazy }
</figure>

## Overview

Open Friday is a personal assistant that you talk to. It starts with Windows, listens for the wake word “Friday”, and answers by voice and in a browser dashboard. It manages tasks, reminders, expenses, habits and notes, reads the news and the weather, and can control the PC.

Common requests, such as the time, timers, arithmetic, unit conversion and planner commands, are handled directly without a language model. Everything else goes to a local model through [Ollama](https://ollama.com), or to an optional cloud model.

All services listen on `127.0.0.1` only. Your planner data is stored in a local SQLite database.

## Features

<div class="grid cards" markdown>

-   **Voice and interface**

    ---

    An offline “Friday” wake word that ignores the word in ordinary speech. Local speech-to-text with faster-whisper, an Edge neural voice or Windows SAPI offline, optional voice ID, a full-screen dashboard with seven colour themes, and a tray app with a floating orb.

-   **Productivity**

    ---

    Tasks with validated due dates, one-off and repeating reminders, snooze and timers, a Today planner, expenses with CSV export, habit streaks, notes with search, a weekly review and meeting alerts.

-   **Information**

    ---

    Weather, news and web search. The time in another city, days until a date, definitions and spelling, calculations and unit conversion, site status, a speed test, your public IP, and on this day in history.

-   **PC and integrations**

    ---

    Media keys, volume, brightness, apps, clipboard, files and screen description. Browser automation, Gmail drafts, Google Calendar through an iCal link, a Telegram bot, GitHub notifications and parcel tracking.

-   **Safety**

    ---

    Secrets, one-time codes and card numbers are redacted before text reaches a model. Actions with side effects need approval, every action is logged, and requests are checked for Host and Origin.

-   **Local first**

    ---

    Instant commands need no model at all. Everything else runs on a local Ollama model unless you add a cloud model, and Local-only mode keeps general chat on the PC.

</div>

## Quick start

=== "Windows (recommended)"

    1. Install the current [Node.js 22 LTS](https://nodejs.org) (22.22 or newer) and [Ollama](https://ollama.com/download).
    2. Clone the repository:

        ```bash
        git clone https://github.com/jishnucz/OpenFriday.git
        ```

    3. Double-click **`Setup Friday.cmd`**. It installs the Python and Node dependencies and, if Ollama has no compatible model, downloads the default one.
    4. Double-click **`Start Friday.cmd`**, then say “Hey Friday”.

=== "Manual (any OS)"

    ```bash
    git clone https://github.com/jishnucz/OpenFriday.git
    cd OpenFriday
    uv sync --extra desktop --extra voice --extra friday-desktop --extra browser
    cd frontend && npm install && cd ..
    ollama pull qwen3.5:2b
    uv run friday gui
    ```

    Then open `http://localhost:5173/friday`. The desktop app and PC control need Windows.

Requirements: Windows 10 or 11, Python 3.11 to 3.13, [uv](https://docs.astral.sh/uv/getting-started/installation/), Node.js 22.22 or newer, Ollama and a microphone. The full walkthrough is in the [setup guide](getting-started/voice-assistant.md).

## What you can say

| Goal | Example |
|---|---|
| Ask anything | “Hey Friday, what's the weather tomorrow?” |
| Add a task | “Add task submit report due Friday” |
| Reschedule | “Move task 1 to tomorrow” |
| Set a reminder | “Remind me to call home tomorrow at 8 am” |
| Repeat a reminder | “Remind me to pay rent every month on the 1st at 10 am” |
| Log spending | “I spent 120 on coffee” |
| Plan the day | “Plan my day” |
| Weekly review | “How was my week?” |

Ask “What can you do?” for the full list. See [Using Friday](friday/usage.md) for the dashboard, the Today planner and troubleshooting.

## Architecture

```
voice or text
 └─> desktop app or dashboard
      └─> Friday server (127.0.0.1:8000)
           ├── instant commands (no model)
           ├─> OmniRoute (127.0.0.1:20128) ─> cloud models (optional)
           └─> Ollama (127.0.0.1:11434) ─> local model and vision
```

The server tries instant commands first. Anything else goes to the cloud model when one is configured, and to the local model otherwise. If the cloud is unreachable, the local model takes over.

The underlying framework (engines, agents, tools, memory, skills and evals) is documented in the [Framework](framework/index.md) section.

## Acknowledgements

Open Friday is a derivative work of two open-source projects:

- **[OpenJarvis](https://github.com/open-jarvis/OpenJarvis).** The local-first personal AI framework from Stanford's [Hazy Research](https://hazyresearch.stanford.edu/) and [Scaling Intelligence Lab](https://scalingintelligence.stanford.edu/). It provides the engine layer, agents, tools, memory, skills, connectors, the eval suite, the Rust security crates, the CLI and the base user interface.
- **[Open Ultron](https://github.com/codeWithNitish01/OpenUltron)** by Nitish. It provides the voice assistant layer: the desktop orb and tray app, the wake word, the dashboard, the OmniRoute engine and the assistant tools.

Open Friday adds the Friday voice and wake word, the planner, meeting alerts, instant commands and voice ID.

If you use the framework in research, please cite the OpenJarvis paper:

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

Open Friday is an independent project. It is not affiliated with or endorsed by the OpenJarvis authors, the Open Ultron author, NVIDIA, OpenRouter or OmniRoute. It is licensed under the [Apache License 2.0](https://github.com/jishnucz/OpenFriday/blob/main/LICENSE).
