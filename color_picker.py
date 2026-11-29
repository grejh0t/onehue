"""Färgväljare: sätter samma färg på alla OpenRGB-devices + SL-fläktarna direkt.

Krav: OpenRGB-server på localhost:6742 + lconnect3_prototype.py i samma mapp.
"""
from tkinter import Tk, colorchooser
from openrgb import OpenRGBClient
from openrgb.utils import RGBColor
import hid
import lconnect3_prototype as sl

# OpenRGB-klient
orgb = OpenRGBClient()

# Växla devices till Direct/Static — hoppa över Lian Li (vi tar den direkt).
for d in orgb.devices:
    if "lian li" in d.name.lower():
        continue
    for mode_name in ("Direct", "Static"):
        mode = next((m for m in d.modes if m.name.lower() == mode_name.lower()), None)
        if mode:
            d.set_mode(mode)
            break

# SL-fläkt via direkt HID
sl_candidates = [d for d in hid.enumerate(0x0CF2, 0xA100) if d.get("interface_number") == 1]
sl_dev = None
if sl_candidates:
    sl_dev = hid.device()
    sl_dev.open_path(sl_candidates[0]["path"])

root = Tk()
root.withdraw()

try:
    while True:
        rgb, _ = colorchooser.askcolor(title="Välj färg för allt")
        if rgb is None:
            break
        r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
        color = RGBColor(r, g, b)

        # OpenRGB (allt utom Lian Li)
        for d in orgb.devices:
            if "lian li" in d.name.lower():
                continue
            d.set_color(color)

        # SL-fläktar direkt (4 fläktar per road, 4 roads — justera om din rigg är annorlunda)
        if sl_dev:
            for road in (1, 2, 3, 4):
                sl.set_static_color(sl_dev, road, (r, g, b), fan_count=4)
finally:
    orgb.disconnect()
    if sl_dev:
        sl_dev.close()
