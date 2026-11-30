#!/usr/bin/env python3
"""Sätt samma färg på all RGB: SL-fläktar direkt via HID + allt annat via OpenRGB-servern.

  rgb_sync.py                synka till aktivt Omarchy-tema och slå på "följ tema"
  rgb_sync.py 8000C0         explicit färg (stänger av "följ tema")
  rgb_sync.py off            släck allt (stänger av "följ tema")
  rgb_sync.py --follow on    följ temat igen (och synka direkt) / --follow off
  rgb_sync.py --hook         theme-set-hook: synka bara om "följ tema" är på
  rgb_sync.py --restore      post-boot-hook: tema om "följ tema", annars senaste färg
  rgb_sync.py --status       skriv tillstånd + temapalett som JSON (rör ingen hårdvara)
  rgb_sync.py --key color4   annan nyckel ur temats colors.toml (även RGB_SYNC_KEY)
  rgb_sync.py --raw          temafärg utan LED-justering

Kräver OpenRGB-server på 127.0.0.1:6742 (systemd --user openrgb.service) med
detektorn "Lian Li Uni Hub - SL" avstängd, annars krockar den med direkt-HID.
"""
import argparse
import colorsys
import fcntl
import json
import os
import pathlib
import sys
import time
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lconnect3_prototype as sl  # noqa: E402

THEME_DIR = pathlib.Path.home() / ".local/state/omarchy/current"
THEME_COLORS = THEME_DIR / "theme/colors.toml"
STATE_FILE = pathlib.Path(os.environ.get("XDG_STATE_HOME", pathlib.Path.home() / ".local/state")) / "rgb-sync/state.json"
MODE_PREFERENCE = ("direct", "static", "custom")

# Palettnycklar som visas i panelen. Nytt format först, äldre alacritty-format som fallback.
PALETTE = [
    ("accent", ("accent", "color4", "normal.blue")),
    ("red", ("color1", "normal.red")),
    ("yellow", ("color3", "normal.yellow")),
    ("green", ("color2", "normal.green")),
    ("cyan", ("color6", "normal.cyan")),
    ("blue", ("color4", "normal.blue")),
    ("magenta", ("color5", "normal.magenta")),
]


def log(msg):
    print(f"[rgb-sync] {msg}", file=sys.stderr, flush=True)


def parse_hex(value):
    v = value.strip().lstrip("#")
    if len(v) != 6 or any(c not in "0123456789abcdefABCDEF" for c in v):
        raise ValueError(f"ogiltig färg: {value!r}")
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def to_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def ledify(rgb, min_sat=0.85):
    """Gör en skärmfärg LED-vänlig: behåll nyansen, höj mättnad och ljusstyrka.

    LED:ar kan inte visa dämpade/gråaktiga toner — #6a6a95 blir i princip vitt
    eftersom alla tre dioder lyser nästan lika mycket. Helt gråa färger (ingen
    nyans) lämnas som vitt.
    """
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    if s < 0.05:
        return (255, 255, 255)
    r, g, b = colorsys.hsv_to_rgb(h, max(s, min_sat), 1.0)
    return (round(r * 255), round(g * 255), round(b * 255))


def _lookup(colors, path):
    node = colors
    for part in path.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node if isinstance(node, str) else None


def theme_colors():
    return tomllib.loads(THEME_COLORS.read_text())


def theme_color(key, colors=None):
    colors = colors if colors is not None else theme_colors()
    # Alla teman har inte "accent" (t.ex. egna teman) — fall tillbaka på blå/magenta ur paletten.
    for k in (key, "color4", "color5", "normal.blue", "normal.magenta", "foreground", "primary.foreground"):
        value = _lookup(colors, k)
        if value:
            if k != key:
                log(f"{key!r} saknas i temat, använder {k!r}")
            return parse_hex(value)
    raise KeyError(f"{key!r} finns inte i {THEME_COLORS}")


def theme_name():
    try:
        return (THEME_DIR / "theme.name").read_text().strip()
    except OSError:
        return ""


def load_state():
    try:
        state = json.loads(STATE_FILE.read_text())
        if isinstance(state, dict):
            return {"follow": bool(state.get("follow", True)), "color": str(state.get("color", ""))}
    except (OSError, ValueError):
        pass
    return {"follow": True, "color": ""}


def save_state(follow, rgb):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"follow": follow, "color": to_hex(rgb), "theme": theme_name(), "updated": int(time.time())}))
    tmp.replace(STATE_FILE)  # atomiskt, så panelens FileView aldrig läser en halv fil


def status():
    state = load_state()
    palette = []
    try:
        colors = theme_colors()
        seen = set()
        for name, keys in PALETTE:
            for k in keys:
                value = _lookup(colors, k)
                if value:
                    led = to_hex(ledify(parse_hex(value)))
                    if led not in seen:
                        seen.add(led)
                        palette.append({"name": name, "theme": value.lower(), "led": led})
                    break
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        log(f"kunde inte läsa temat: {e}")
    print(json.dumps({**state, "theme": theme_name(), "palette": palette}))


def set_fans(rgb):
    # Om hubben precis återställts tar det ~1 s innan controllern är tillbaka.
    for _ in range(6):
        devs = [d for d in sl.hid.enumerate(sl.VID, sl.PID) if d.get("interface_number") in (1, -1)]
        if devs:
            break
        time.sleep(0.5)
    else:
        log("SL-fläktar: hittade ingen controller")
        return
    dev = sl.hid.device()
    dev.open_path(devs[0]["path"])
    try:
        sl.init(dev)
        for road in (1, 2, 3, 4):
            sl.set_static_color(dev, road_id=road, rgb=rgb, fan_count=4)
        log("SL-fläktar: ok")
    finally:
        dev.close()


def set_openrgb(rgb, wait):
    from openrgb import OpenRGBClient
    from openrgb.utils import RGBColor

    deadline = time.monotonic() + wait
    while True:
        try:
            client = OpenRGBClient("127.0.0.1", 6742, "rgb-sync")
            break
        except (ConnectionRefusedError, TimeoutError, OSError) as e:
            if time.monotonic() >= deadline:
                log(f"OpenRGB: ingen server på 127.0.0.1:6742 ({e})")
                return
            time.sleep(1)

    color = RGBColor(*rgb)
    try:
        for d in client.devices:
            name = d.name or f"device {d.id}"
            if "lian li" in name.lower():
                continue  # tas direkt via HID
            try:
                modes = {m.name.lower(): m for m in d.modes}
                mode = next((modes[m] for m in MODE_PREFERENCE if m in modes), None)
                if mode:
                    d.set_mode(mode)
                d.set_color(color)
                log(f"OpenRGB {name}: ok ({mode.name if mode else 'aktuellt läge'})")
            except Exception as e:  # en trasig enhet ska inte stoppa resten
                log(f"OpenRGB {name}: misslyckades ({e})")
    finally:
        client.disconnect()


def apply(rgb, follow, wait):
    log("färg " + to_hex(rgb))
    # Snabba temabyten/klick ska inte skriva till hårdvaran samtidigt.
    lock_dir = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
    with open(lock_dir / "rgb-sync.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        save_state(follow, rgb)  # först, så baren visar den nya färgen direkt
        try:
            set_fans(rgb)
        except Exception as e:
            log(f"SL-fläktar: misslyckades ({e})")
        set_openrgb(rgb, wait)


def theme_led(args):
    theme = theme_color(args.key)
    rgb = theme if args.raw else ledify(theme)
    log(f"tema {args.key} {to_hex(theme)} -> LED {to_hex(rgb)}")
    return rgb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("color", nargs="?", help="hex (t.ex. 8000C0) eller 'off'")
    ap.add_argument("--key", default=os.environ.get("RGB_SYNC_KEY", "accent"))
    ap.add_argument("--wait", type=float, default=30, help="sekunder att vänta på OpenRGB-servern")
    ap.add_argument("--raw", action="store_true", help="skicka temafärgen utan LED-justering")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--follow", choices=("on", "off"))
    group.add_argument("--hook", action="store_true")
    group.add_argument("--restore", action="store_true")
    group.add_argument("--status", action="store_true")
    args = ap.parse_args()

    if args.status:
        return status()

    state = load_state()

    if args.color:
        rgb = (0, 0, 0) if args.color.lower() == "off" else parse_hex(args.color)
        return apply(rgb, False, args.wait)

    if args.follow == "off":
        current = parse_hex(state["color"]) if state["color"] else theme_led(args)
        save_state(False, current)
        return log("följ tema: av")

    if args.hook and not state["follow"]:
        return log("följ tema är av — rör inte RGB vid temabyte")

    if args.restore and not state["follow"] and state["color"]:
        return apply(parse_hex(state["color"]), False, args.wait)

    # Standard, --follow on, --hook (följ på) och --restore (följ på): temafärgen.
    apply(theme_led(args), True, args.wait)


if __name__ == "__main__":
    main()
