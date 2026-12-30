#!/usr/bin/env bash
# Check the unified Colorshell launcher and helper backends without opening real chat DBs or a second shell.
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
export HOME="$temp" XDG_RUNTIME_DIR="$temp/run" XDG_CONFIG_HOME="$temp/config"
export XDG_DATA_HOME="$temp/data" XDG_STATE_HOME="$temp/state" CODEX_HOME="$temp/codex"
mkdir -p "$temp/bin" "$XDG_CONFIG_HOME" "$XDG_RUNTIME_DIR"
cp -R core/colorshell "$XDG_CONFIG_HOME/"
printf '%s\n' '#!/bin/sh' 'test "$1" = -m' > "$temp/bin/gjs"
chmod +x "$temp/bin/gjs"
export PATH="$temp/bin:$PATH"

core/colorshell-bin/colorshell
cp "$XDG_RUNTIME_DIR/colorshell/colorshell" "$temp/shell.mjs"
node --check "$temp/shell.mjs"
grep -q 'get_user_data_dir.*colorshell/resources\.gresource' "$temp/shell.mjs"
grep -q 'COLORSHELL_NOTIFICATION_MONITOR' "$temp/shell.mjs"
grep -q 'COLORSHELL_NOTIFICATION_SOUND' "$temp/shell.mjs"
grep -q 'COLORSHELL_NOTIFICATION_SINK' "$temp/shell.mjs"
grep -q 'COLORSHELL_AI' "$temp/shell.mjs"
grep -q 'codex-history\.py' "$temp/shell.mjs"
grep -q 'opencode-history\.py' "$temp/shell.mjs"
grep -q 'kezz-settings-window' "$temp/shell.mjs"

for name in codex opencode; do
    python3 -I "core/colorshell/$name-history.py" | python3 -c '
import json, sys
data = json.load(sys.stdin)
assert data["chats"] == [] and data["conversations"] == 0'
done

PYTHONPATH="core/colorshell" python3 -c '
import custom_modes, device_backend
line, clk, khz = custom_modes.timing(1920, 1080, 75)
assert line.startswith("modeline ")
assert len(device_backend.shader({}, [{"id": 0, "name": "eDP-1"}])) > 20
'

luac -p core/hypr/hyprland.lua
echo 'Unified Colorshell launcher, Lua config and helper backends OK'
