"""Testa att sätta röd på varje device separat och visa resultat."""
from openrgb import OpenRGBClient
from openrgb.utils import RGBColor

c = OpenRGBClient()
red = RGBColor(255, 0, 0)

for i, d in enumerate(c.devices):
    print(f"\n[{i}] {d.name} (type={d.type.name})")
    print(f"    current mode: {d.active_mode}")
    try:
        for mode_name in ("Direct", "Static", "Custom"):
            mode = next((m for m in d.modes if m.name.lower() == mode_name.lower()), None)
            if mode:
                d.set_mode(mode)
                print(f"    satte mode: {mode.name}")
                break
        d.set_color(red)
        print(f"    satte röd på {len(d.leds)} LEDs")
    except Exception as e:
        print(f"    FEL: {e}")

c.disconnect()
