#!/bin/sh
# Runs the actual Lua hook and Python CLI. Nothing touches a compositor or LEDs.
set -eu
cd "$(dirname "$0")"
lua=""
for candidate in lua5.4 lua texlua; do
    if command -v "$candidate" >/dev/null 2>&1; then
        lua="$candidate"
        break
    fi
done
if [ -z "$lua" ]; then
    echo "Install Lua 5.4 or texlua to run the integration test." >&2
    exit 77
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
XDG_CONFIG_HOME="$tmp/config with ' quote"
XDG_RUNTIME_DIR="$tmp/runtime"
HYPRLAND_INSTANCE_SIGNATURE=audit-lua
LIGHT_TEST_LOG="$tmp/hardware.log"
PYTHONDONTWRITEBYTECODE=1
PYTHONPATH="$tmp/mock"
PATH="$tmp/bin:$PATH"
export XDG_CONFIG_HOME XDG_RUNTIME_DIR HYPRLAND_INSTANCE_SIGNATURE LIGHT_TEST_LOG PYTHONDONTWRITEBYTECODE PYTHONPATH PATH

mkdir -p "$XDG_CONFIG_HOME/hypr-razer-shortcuts" "$tmp/bin" "$XDG_RUNTIME_DIR" "$tmp/mock/openrazer"
cp shortcut_lighting.py shortcut_lighting.lua layout.json "$XDG_CONFIG_HOME/hypr-razer-shortcuts/"
cat >"$tmp/bin/hyprctl" <<'STUB'
#!/bin/sh
test "$*" = "-j binds" || exit 1
printf '%s\n' '[{"modmask":64,"key":"q"},{"modmask":65,"key":"c"}]'
STUB
chmod +x "$tmp/bin/hyprctl"
touch "$tmp/mock/openrazer/__init__.py"
cat >"$tmp/mock/openrazer/client.py" <<'PY'
from pathlib import Path
import os
from types import SimpleNamespace
log = Path(os.environ["LIGHT_TEST_LOG"])
def save(message):
    with log.open("a") as out:
        print(message, file=out)
class Matrix(dict):
    reset = dict.clear
class Advanced:
    rows, cols = (6, 22)
    def __init__(self):
        self.matrix = Matrix()
    def restore(self):
        save("restore")
    def draw(self):
        save(str(sorted(self.matrix.items())))
class Device:
    name = "Razer BlackWidow V4 X"
    def __init__(self):
        self.fx = SimpleNamespace(advanced=Advanced())
    def has(self, key):
        return key == "lighting_led_matrix"
class DeviceManager:
    devices = [Device()]
PY
python3 "$XDG_CONFIG_HOME/hypr-razer-shortcuts/shortcut_lighting.py" check
test ! -e "$LIGHT_TEST_LOG"
"$lua" test_shortcut_lighting.lua
python3 - <<'PY'
import os
from pathlib import Path
steps = Path(os.environ["LIGHT_TEST_LOG"]).read_text().splitlines()
assert [line != "restore" for line in steps] == [False, True, True, True, False, False, False, True, False], steps
assert steps[1] == steps[3] == steps[7] != steps[2], steps
print("Lua and Python integration: press, release, Shift, reload, stale dispatches, and quoted paths passed.")
PY
