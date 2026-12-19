#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
project=$(cd -- "$(dirname -- "$0")" && pwd)
workdir=${STEAMDECK_CU_CODEX_DIR:-$HOME}
launcher_python=python3
if [[ -x "$project/.venv/bin/python" ]]; then
    launcher_python="$project/.venv/bin/python"
fi

exec konsole -platform xcb --separate --fullscreen --hide-menubar --hide-tabbar \
    --hold --workdir "$workdir" \
    -e "$launcher_python" "$project/scripts/codex-voice.py" codex "$@"
