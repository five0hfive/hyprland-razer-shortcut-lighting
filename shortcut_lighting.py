#!/usr/bin/env python3
"""Show Hyprland's Super and Super+Shift binds on an OpenRazer LED matrix."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

MASKS = (0, 64, 65)
HERE = Path(__file__).resolve().parent


def read_config(path):
    conf = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(conf, dict):
        raise ValueError("layout must be a JSON object")
    rows, cols = conf["matrix_size"]
    if any(type(n) is not int or not 1 <= n <= 128 for n in (rows, cols)):
        raise ValueError("matrix_size must contain two positive integers (max. 128)")
    if not isinstance(conf["device"], str) or not conf["device"].strip():
        raise ValueError("device must be an OpenRazer device name")
    for mapping in ("keys", "keycodes"):
        if not isinstance(conf[mapping], dict):
            raise ValueError(f"{mapping} must be a JSON object")
        for key, (r, c) in conf[mapping].items():
            if type(r) is not int or type(c) is not int or not (0 <= r < rows and 0 <= c < cols):
                raise ValueError(f"{mapping}.{key} is outside the configured matrix")
    palette = conf["colors"]
    if not isinstance(palette, dict) or "default" not in palette:
        raise ValueError("colors must be a JSON object with a default color")
    for rgb in palette.values():
        if not isinstance(rgb, list) or len(rgb) != 3 or any(type(n) is not int or not 0 <= n <= 255 for n in rgb):
            raise ValueError("colors must be RGB triples (0–255)")
    for layer in ("super", "super_shift"):
        overrides = conf.get(layer, {})
        if not isinstance(overrides, dict) or any(
                not isinstance(colour, str) or colour not in palette for colour in overrides.values()):
            raise ValueError(f"{layer} must map keys to known colors")
    return conf


def active_keys(conf, mask):
    binds = json.loads(subprocess.check_output(["hyprctl", "-j", "binds"], timeout=2))
    if not isinstance(binds, list):
        raise ValueError("hyprctl returned an unexpected keyboard bind list")
    keys, missing = {}, set()
    for bind in binds:
        if not isinstance(bind, dict) or not isinstance(bind.get("key") or "", str):
            continue
        key = (bind.get("key") or "").lower()
        # The default submap is represented as an empty string in Hyprland.
        if (bind.get("modmask") != mask or bind.get("mouse") or bind.get("submap")
                or key.startswith("mouse")):
            continue
        code = bind.get("keycode")
        name = f"code:{code}" if code else key
        coord = conf["keycodes"].get(str(code)) if code else conf["keys"].get(key)
        if coord is None:
            if name:
                missing.add(name)
        else:
            layer = conf.get("super_shift" if mask == 65 else "super", {})
            colour = layer.get(name, layer.get("*", "default"))
            keys[tuple(coord)] = conf["colors"][colour]
    return keys, missing


def get_keyboard(conf):
    from openrazer.client import DeviceManager
    kb = next((device for device in DeviceManager().devices
               if device.name == conf["device"] and device.has("lighting_led_matrix")), None)
    if kb is None:
        raise ValueError(f"No OpenRazer LED matrix found for {conf['device']!r}")
    adv = kb.fx.advanced
    if (adv.rows, adv.cols) != tuple(conf["matrix_size"]):
        raise ValueError(f"OpenRazer reports a {adv.rows}×{adv.cols} matrix; check matrix_size")
    return adv


def render(conf, mask):
    adv = get_keyboard(conf)
    try:
        keys, _ = active_keys(conf, mask) if mask else ({}, set())
        if not keys:
            adv.restore()
            return
        adv.matrix.reset()
        for pos, rgb in keys.items():
            adv.matrix[pos] = tuple(rgb)
        adv.draw()
    except Exception:
        try:
            adv.restore()
        except Exception:
            pass
        raise


def update_state(conf, action, mask=0, timestamp=None, generation=None,
                 sequence=None, epoch=None):
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    instance = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
    if re.fullmatch(r"[a-zA-Z0-9._-]+", instance) is None:
        raise ValueError("Unexpected Hyprland instance signature")
    path = runtime / ("hypr-razer-shortcuts-" + instance + ".json")
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+", encoding="ascii") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        try:
            state = json.load(file)
        except (ValueError, TypeError):
            state = {}
        if not isinstance(state, dict):
            state = {}
        render_mask = mask
        if action == "sequence-event":
            previous = state.get("epoch", -1)
            latest = state.get("sequence", 0)
            if type(previous) is not int or type(latest) is not int:
                previous, latest = -1, 0
            if epoch < previous or (epoch == previous and sequence <= latest):
                return
            state = {"epoch": epoch, "sequence": sequence}
        elif action == "begin":
            # Compatibility when updating the Python script before Lua.
            if "epoch" in state:
                return
            generation = secrets.token_hex(16)
            state = {"generation": generation, "sequence": 0}
            render_mask = None
        elif action == "ordered-event":
            latest = state.get("sequence", 0)
            if ("epoch" in state or generation != state.get("generation")
                    or (type(latest) is int and sequence <= latest)):
                return
            state["sequence"] = sequence
        elif action == "event":
            if "epoch" in state or "generation" in state:
                return
            last = state.get("timestamp")
            if timestamp is not None and type(last) is int and (timestamp - last) % (2**32) > 2**31:
                return
            state = {"timestamp": timestamp}
        else:  # Manual reset keeps the active event watermark.
            render_mask = 0
            if "epoch" not in state and "generation" not in state:
                state = {"timestamp": None}
        # A failed newer event must not let an older queued event reverse it.
        # Commit the watermark first, keeping the lock through the hardware call.
        file.seek(0)
        json.dump(state, file)
        file.truncate()
        file.flush()
        if render_mask is not None:
            render(conf, render_mask)
        return generation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=HERE / "layout.json")
    sub = parser.add_subparsers(dest="action", required=True)
    event = sub.add_parser("event", help=argparse.SUPPRESS)
    event.add_argument("mask", type=int, choices=MASKS)
    event.add_argument("timestamp", type=int)
    ordered = sub.add_parser("ordered-event", help=argparse.SUPPRESS)
    ordered.add_argument("mask", type=int, choices=MASKS)
    ordered.add_argument("generation")
    ordered.add_argument("sequence", type=int)
    sequenced = sub.add_parser("sequence-event", help=argparse.SUPPRESS)
    sequenced.add_argument("mask", type=int, choices=MASKS)
    sequenced.add_argument("epoch", type=int)
    sequenced.add_argument("sequence", type=int)
    sub.add_parser("begin", help=argparse.SUPPRESS)
    sub.add_parser("check", help="Check mapped and unmapped binds without changing lighting")
    sub.add_parser("reset", help="Restore the OpenRazer lighting effect")
    args = parser.parse_args()
    try:
        conf = read_config(args.config)
        if args.action == "check":
            for mask, label in ((64, "Super"), (65, "Super+Shift")):
                keys, missing = active_keys(conf, mask)
                print(f"{label}: {len(keys)} mapped LEDs")
                if missing:
                    print("  unmapped:", ", ".join(sorted(missing)))
        elif args.action == "sequence-event":
            if args.epoch < 0 or args.sequence < 1:
                raise ValueError("Unexpected event sequence")
            update_state(conf, args.action, mask=args.mask,
                         epoch=args.epoch, sequence=args.sequence)
        elif args.action == "begin":
            print(update_state(conf, "begin") or "")
        elif args.action == "ordered-event":
            update_state(conf, args.action, mask=args.mask,
                         generation=args.generation, sequence=args.sequence)
        elif args.action == "event":
            update_state(conf, args.action, mask=args.mask, timestamp=args.timestamp)
        else:
            update_state(conf, args.action)
    except (OSError, ValueError, KeyError, TypeError, ImportError, subprocess.SubprocessError) as err:
        parser.exit(1, f"Shortcut lighting: {err}\n")


if __name__ == "__main__":
    main()
