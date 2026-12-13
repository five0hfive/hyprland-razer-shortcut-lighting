# Hyprland Razer Shortcut Lighting

Hold Super to light up the keys with Hyprland binds. Hold Super+Shift for the second layer. Release Super to restore the previous lighting effect. This reads the compositor's active binds; it does not change them.

## Requirements

- Hyprland with Lua config support and the `input.keyboard.key` event (tested on Hyprland 0.57.2).
- Python 3 and the OpenRazer Python client. OpenRazer's daemon and drivers must already recognize the keyboard.
- A Razer keyboard exposing a per-key LED matrix through OpenRazer. The included layout is for the **BlackWidow V4 X**. Other models need their own matrix mapping and have not been tested.

## Setup

Extract the release ZIP, open a terminal in the folder containing `shortcut_lighting.py`, and run:

```sh
case "${XDG_CONFIG_HOME:-}" in
    /*) dir="$XDG_CONFIG_HOME/hypr-razer-shortcuts" ;;
    *)  dir="$HOME/.config/hypr-razer-shortcuts" ;;
esac
mkdir -p "$dir"
cp -n shortcut_lighting.py shortcut_lighting.lua layout.json "$dir/"
python3 "$dir/shortcut_lighting.py" check
```

Add this once to your Hyprland Lua config, then reload Hyprland:

```lua
local config = os.getenv("XDG_CONFIG_HOME")
if not config or config:sub(1, 1) ~= "/" then config = os.getenv("HOME") .. "/.config" end
dofile(config .. "/hypr-razer-shortcuts/shortcut_lighting.lua")
```

Hold Super or Super+Shift to check the overlay. The overlay shows only binds assigned to Super or Super+Shift. It does not show mouse binds or binds from submaps, and Ctrl or Alt does not change the displayed layer. If another app controls the same LEDs, the two may conflict.

## Update

Copy the two new scripts over the installed copies, then reload Hyprland. Keep your existing `layout.json` if you have customized it.

```sh
case "${XDG_CONFIG_HOME:-}" in
    /*) dir="$XDG_CONFIG_HOME/hypr-razer-shortcuts" ;;
    *)  dir="$HOME/.config/hypr-razer-shortcuts" ;;
esac
cp shortcut_lighting.py shortcut_lighting.lua "$dir/"
```

## Customize

Edit `layout.json` in the installed folder:

- `device` is the exact device name reported by OpenRazer; `matrix_size` is `[rows, columns]`.
- `keys` maps lower-case Hyprland key names to zero-based `[row, column]` coordinates. `keycodes` maps numeric bind codes from `hyprctl -j binds` to coordinates.
- Define RGB triples in `colors`. Add overrides under `super` or `super_shift`, using names like `"q": "attention"` or `"code:87": "alternate"`. The `*` entry sets the fallback color for that layer.
- To light a macro key in response to a numpad binding, map the bind's numeric code to the macro key's LED coordinate. This does not remap physical input.

Run `python3 "$dir/shortcut_lighting.py" check` to find bind keys with no mapping. This check does not change the LEDs. If the key colors do not appear, verify that OpenRazer recognizes the keyboard and reload Hyprland from the active session.

## Uninstall

Release Super, remove the `dofile` line, and reload Hyprland to stop new lighting events. From that Hyprland session, run `python3 "$dir/shortcut_lighting.py" reset` to restore the lighting effect, then remove the installed folder.
