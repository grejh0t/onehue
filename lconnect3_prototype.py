"""
Minimal L-Connect 3 prototyp — sätter statisk färg på en Lian Li UNI FAN SL v1.8.

Kräver: pip install hidapi

Kör på Linux (eller Windows om du vill jämföra mot L-Connect). På Linux:
  sudo sh -c 'echo "SUBSYSTEMS==\"usb\", ATTRS{idVendor}==\"0cf2\", MODE=\"0666\"" > /etc/udev/rules.d/60-lianli.rules'
  sudo udevadm control --reload && sudo udevadm trigger

Protokoll: se HID-PROTOCOL.md i samma mapp.
"""
import time

try:
    # Linux: hidraw-backend går via /dev/hidrawN (kernelns usbhid), som användaren
    # redan har ACL på via uaccess. Default-`hid` på Linux är libusb-backend och
    # kräver att kernel-drivern kopplas loss.
    import hidraw as hid
except ImportError:
    import hid

VID = 0x0CF2

# Output-rapport ID 0xE0 = 352 databytes + report-ID (från report descriptor).
# Windows-hidapi pad:ar själv till OutputReportByteLength; Linux hidraw gör det
# inte, och för korta SET_REPORT ignoreras av controllern.
REPORT_LEN = 353

# Paus efter varje paket, samma takt som L-Connect 3 (se _write).
WRITE_INTERVAL = 0.040
PID = 0xA100

# SL-fläkt har 8 inner-LED och 12 outer-LED per fläkt, max 4 fläktar per "road".
INNER_LEDS_PER_FAN = 8
OUTER_LEDS_PER_FAN = 12
MAX_FANS_PER_ROAD = 4


def encode_color(rgb):
    """Strömclamp (R+G+B ≤ 459) och wire-ordning R,B,G."""
    r, g, b = rgb
    total = r + g + b
    scale = 459 / total if total > 459 else 1.0
    return [int(r * scale), int(b * scale), int(g * scale)]


def _write(dev, data, attempts=4):
    # 0xE0 ÄR report-ID — skicka paketet som det är, hidapi pad:ar till 353 bytes.
    buf = bytes(data).ljust(REPORT_LEN, b"\x00")
    # L-Connect 3 köar alla kommandon och skickar ETT var 40:e ms (setInterval 40 i
    # app.js). Utan pausen dränker vi den interna USB2-hubbens transaction translator
    # (Genesys 05e3:0608): "clear tt ... error -71", porten går inte att återställa
    # och hela hubben — inklusive NZXT Kraken på samma hubb — kopplas bort.
    for attempt in range(attempts):
        try:
            n = dev.write(buf)
        except OSError as e:
            n, err = -1, str(e)
        else:
            err = dev.error() if n < 0 else ""
        time.sleep(WRITE_INTERVAL)
        if n >= 0:
            return
        time.sleep(0.2 * (attempt + 1))  # låt hubben hämta sig innan omförsök
    raise RuntimeError(f"write failed: {err}")


def init(dev):
    """Version-check + keep-alive. Behövs efter varje power-cycle av controllern."""
    _write(dev, [0xE0, 0x50, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00])
    _write(dev, [0xE0, 0x55, 0x05, 0x00])


def prepare_road(dev, road_id, light_count):
    """E0 10 40 <road> <count> 00 00 — säg åt controllern hur många LED som är anslutna."""
    _write(dev, [0xE0, 0x10, 0x40, road_id, light_count, 0x00, 0x00])


def set_static_color(dev, road_id, rgb, fan_count):
    """Måla alla LED på en road med samma färg."""
    enc = encode_color(rgb)

    inner_header = [0xE0, 0x30 + 2 * (road_id - 1)]
    outer_header = [0xE0, 0x30 + 2 * (road_id - 1) + 1]

    inner_payload = enc * INNER_LEDS_PER_FAN * fan_count
    outer_payload = enc * OUTER_LEDS_PER_FAN * fan_count

    inner_payload += [0] * (24 * (MAX_FANS_PER_ROAD - fan_count))
    outer_payload += [0] * (24 * (MAX_FANS_PER_ROAD - fan_count))

    prepare_road(dev, road_id, (INNER_LEDS_PER_FAN + OUTER_LEDS_PER_FAN) * fan_count)
    _write(dev, inner_header + inner_payload)
    _write(dev, outer_header + outer_payload)

    # Effektpaket: modeIndex=1 (Static Color), speed=0, dir=0, brightness=full
    r = road_id - 1
    _write(dev, [0xE0, 0x10 + 2 * r,     1, 0, 0, 0])  # inner
    _write(dev, [0xE0, 0x10 + 2 * r + 1, 1, 0, 0, 0])  # outer


def main():
    # MI_01 är HID-interfacet (MI_00 är nåt annat, nån slags bulk-endpoint).
    candidates = [d for d in hid.enumerate(VID, PID) if d.get("interface_number") in (1, -1)]
    assert candidates, "Hittade ingen SL v1.8 — kolla udev-regel och att inget annat program (L-Connect) har den öppen."
    path = candidates[0]["path"]

    dev = hid.device()
    dev.open_path(path)
    try:
        init(dev)
        # Prova alla 4 roads med 4 fläktar vardera — något av dem kommer matcha riggen.
        for rid in (1, 2, 3, 4):
            set_static_color(dev, road_id=rid, rgb=(180, 0, 220), fan_count=4)
        print("Skickat. Om LEDs inte ändrade färg: kolla paketlängd (HID report size) och om 0x00 report-ID ska skippas.")
    finally:
        dev.close()


if __name__ == "__main__":
    main()
