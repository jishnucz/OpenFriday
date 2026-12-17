# Security Policy

## Supported versions

Open Friday is developed on the `main` branch. Security fixes go to `main` and to the latest release, if any.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub:
[Report a vulnerability](https://github.com/jishnucz/OpenFriday/security/advisories/new).

Do not open a public issue for a security problem. Include what you found, how to reproduce it, and what an attacker could do with it. Do not include real API keys or personal data.

You can expect an acknowledgement within 7 days. Once a fix is ready, the advisory is published with credit to the reporter, unless you ask to stay anonymous.

## Scope

In scope:

- The Friday server, desktop app, voice pipeline and dashboard in this repository.
- Ways for text from email, web pages or other tool results to trigger actions the user did not ask for.
- Exposure of `~/.openjarvis/friday.db`, `cloud-keys.env` or other local data.

Out of scope:

- Vulnerabilities in Ollama, OmniRoute, browsers or other third-party software. Report those to their maintainers.
- Running the server on an untrusted network or binding it to a public address, which the documentation advises against.

The threat model and current controls are described in [SECURITY-ASSESSMENT.md](SECURITY-ASSESSMENT.md).
