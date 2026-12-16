#!/usr/bin/env bash
# friday-wrapper.sh — symlinked to ~/.local/bin/friday.
# Activates the managed venv and execs the real friday CLI.

OPENJARVIS_HOME="${OPENJARVIS_HOME:-$HOME/.openjarvis}"
VENV="$OPENJARVIS_HOME/.venv"

if [[ ! -d "$VENV" ]]; then
    echo "friday: venv not found at $VENV" >&2
    echo "Re-run the installer: curl -fsSL https://jishnucz.github.io/OpenFriday/install.sh | bash" >&2
    exit 1
fi

exec "$VENV/bin/friday" "$@"
