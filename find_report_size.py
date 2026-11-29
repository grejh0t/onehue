"""Testa utan 0x00-prefix: 0xE0 är själv report-ID."""
import hid

VID, PID = 0x0CF2, 0xA100
path = [d for d in hid.enumerate(VID, PID) if d.get("interface_number") == 1][0]["path"]
dev = hid.device()
dev.open_path(path)

# Version-check (0xE0 är report-ID, inte en vanlig data-byte)
payload = [0xE0, 0x50, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00]

for size in [8, 9, 65, 129, 193, 257, 321, 353]:
    buf = bytes(payload + [0] * (size - len(payload)))
    n = dev.write(buf)
    print(f"size={size:5d}  n={n}  err={dev.error()!r}")
    if n > 0:
        print(f"→ hittat: total paketlängd = {size}")
        break
dev.close()
