#!/usr/bin/env bash
# Check the actual launcher without starting a second desktop shell or opening real chat databases.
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

build() {
    COLORSHELL_AI="$1" core/colorshell-bin/colorshell
    cp "$XDG_RUNTIME_DIR/colorshell/colorshell" "$temp/shell.mjs"
    node --check "$temp/shell.mjs"
    grep -q '^function localDeviceButtons()' "$temp/shell.mjs"
    grep -q '^    localDeviceButtons(),' "$temp/shell.mjs"
    grep -q 'GLib.get_user_data_dir() + "/colorshell/resources.gresource"' "$temp/shell.mjs"
    grep -q 'GLib.getenv("COLORSHELL_NOTIFICATION_MONITOR")' "$temp/shell.mjs"
}
build agy
grep -q 'const agyPath' "$temp/shell.mjs"
cp "$temp/shell.mjs" "$temp/original.mjs"
build codex
grep -q 'const codexReader' "$temp/shell.mjs"
grep -q '"opencode-chats": createAiHistory' "$temp/shell.mjs"
grep -q '"ai-chats": createAiHistory' "$temp/shell.mjs"
# An incompatible AI patch must leave the bundled tab usable.
echo 'invalid patch' > "$XDG_CONFIG_HOME/colorshell/codex.patch"
build codex 2>"$temp/fallback.log"
cmp "$temp/shell.mjs" "$temp/original.mjs"
for name in codex opencode; do
    python3 -I "core/colorshell/$name-history.py" | python3 -c '
import json, sys
data = json.load(sys.stdin)
assert data["chats"] == [] and data["conversations"] == 0'
done
echo 'Colorshell launcher and empty histories OK'
