---
title: Framework
description: The OpenJarvis framework that Open Friday is built on.
---

# Framework

Open Friday is built on [OpenJarvis](https://github.com/open-jarvis/OpenJarvis), the local-first personal AI framework from Stanford's [Hazy Research](https://hazyresearch.stanford.edu/) and [Scaling Intelligence Lab](https://scalingintelligence.stanford.edu/). The pages in this section document that framework as it ships inside this repository.

!!! note "Looking for the voice assistant?"

    To install and use Friday, start with [Set up Friday](../getting-started/voice-assistant.md) and [Using Friday](../friday/usage.md). You do not need this section to use the assistant.

## What the framework provides

| Layer | What it does |
|---|---|
| Intelligence | Picks a model for the hardware and manages the catalogue of local models |
| Engine | One interface over Ollama, vLLM, SGLang, llama.cpp, MLX, LM Studio and cloud APIs |
| Agents | Multi-step reasoning with tool use, from simple chat to orchestrated workflows |
| Tools and memory | Web search, calculator, file access, code execution, retrieval, persistent memory and external MCP servers |
| Learning | Traces from each interaction feed improvements to prompts, agents and models |

The framework's command-line interface is available as `friday`:

```bash
uv run friday                     # chat in the terminal
uv run friday ask "Summarize this repo"
uv run friday doctor              # check the installation
uv run friday serve               # OpenAI-compatible API server
```

## In this section

- **[Getting Started](../getting-started/installation.md).** Installing the framework, the quick start and configuration.
- **[Showcase](../showcase/index.md) and [Tutorials](../tutorials/index.md).** Example setups built with the framework.
- **[Architecture](../architecture/overview.md).** The design of each layer and how a query flows through them.
- **[User Guide](../user-guide/cli.md).** The CLI, the Python SDK, agents, tools, memory, the scheduler, evaluations and security.
- **[API Reference](../api-reference/friday/index.md).** Generated from the source code.

The research behind the framework, including the OpenJarvis paper and citation, is on the [OpenJarvis project page](https://github.com/open-jarvis/OpenJarvis).
