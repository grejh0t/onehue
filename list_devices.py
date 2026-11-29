from openrgb import OpenRGBClient

c = OpenRGBClient()
print(f"{len(c.devices)} devices:")
for i, d in enumerate(c.devices):
    print(f"  [{i}] {d.name} — type={d.type.name}, zones={len(d.zones)}, leds={len(d.leds)}")
    modes = [m.name for m in d.modes]
    print(f"       modes: {', '.join(modes)}")
c.disconnect()
