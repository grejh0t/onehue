"""Sätt samma färg på ALLT som OpenRGB känner (fläktar, keyboard, mus, GPU, osv).

Krav:
  pip install openrgb-python
  OpenRGB måste köras med server aktiverad. Två sätt:
    - GUI: Settings → "Start Server" i:ad → starta om OpenRGB.
    - CLI: openrgb --server
"""
from openrgb import OpenRGBClient
from openrgb.utils import RGBColor


def set_all(r, g, b):
    client = OpenRGBClient()  # default localhost:6742
    color = RGBColor(r, g, b)
    for dev in client.devices:
        dev.set_color(color)
    client.disconnect()


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2 and len(sys.argv[1]) == 6:
        hex_ = sys.argv[1]
        set_all(int(hex_[0:2], 16), int(hex_[2:4], 16), int(hex_[4:6], 16))
    else:
        set_all(180, 0, 220)  # lila default
