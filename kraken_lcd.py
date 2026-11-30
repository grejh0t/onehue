#!/usr/bin/env python3
"""Rendera en LCD-bild till NZXT Kraken Z (320x320, rund) från aktivt Omarchy-tema.

  kraken_lcd.py render [ut.png]   skapa bilden, rör ingen hårdvara
  kraken_lcd.py apply             skapa + ladda upp via liquidctl

Bilden = temats bakgrundsbild, mittbeskuren till kvadrat, med en tunn ring i
temats accentfärg längs LCD:ns kant.
"""
import os
import pathlib
import subprocess
import sys
import tomllib

from PIL import Image, ImageDraw, ImageOps

STATE = pathlib.Path.home() / ".local/state/omarchy/current"
SIZE = 320
OUT = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "kraken-lcd.png"
HERE = pathlib.Path(__file__).resolve().parent
LIQUIDCTL = HERE / ".venv/bin/liquidctl"


def log(msg):
    print(f"[kraken-lcd] {msg}", file=sys.stderr, flush=True)


def accent():
    colors = tomllib.loads((STATE / "theme/colors.toml").read_text())
    for key in ("accent", "color4"):
        if isinstance(colors.get(key), str):
            return colors[key]
    normal = colors.get("normal", {})
    return normal.get("blue", "#ffffff") if isinstance(normal, dict) else "#ffffff"


def render(out=OUT):
    bg_path = (STATE / "background").resolve()
    img = Image.open(bg_path)
    img = ImageOps.exif_transpose(img).convert("RGB")
    img = ImageOps.fit(img, (SIZE, SIZE), Image.LANCZOS, centering=(0.5, 0.5))

    # Tunn accentring precis innanför den runda LCD-kanten.
    ring = ImageDraw.Draw(img)
    w = 6
    ring.ellipse((w // 2, w // 2, SIZE - 1 - w // 2, SIZE - 1 - w // 2), outline=accent(), width=w)

    img.save(out)
    log(f"renderad {out} från {bg_path.name}")
    return out


def apply():
    path = render()

    def liquidctl(*args):
        return subprocess.run([sys.executable, "-W", "ignore", str(LIQUIDCTL), "--match", "kraken", *args],
                              capture_output=True, text=True)

    upload = ("set", "lcd", "screen", "static", str(path))
    r = liquidctl(*upload)
    if r.returncode != 0:
        # Efter kallstart kan enheten behöva initialize först. Görs bara då, så att
        # pumpens inställningar inte rörs i onödan.
        log("uppladdning misslyckades, kör initialize och försöker igen")
        if liquidctl("initialize").returncode == 0:
            r = liquidctl(*upload)
    if r.returncode != 0:
        log(f"LCD: misslyckades ({(r.stderr.strip().splitlines() or ['okänt fel'])[-1]})")
        return 1
    log("LCD: ok")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "render"
    if cmd == "render":
        render(pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else OUT)
    elif cmd == "apply":
        sys.exit(apply())
    else:
        sys.exit(__doc__)
