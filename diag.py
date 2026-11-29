import hid

VID, PID = 0x0CF2, 0xA100
for d in hid.enumerate(VID, PID):
    print(d)

path = [d for d in hid.enumerate(VID, PID) if d.get("interface_number") == 1][0]["path"]
dev = hid.device()
dev.open_path(path)

payload = [0x00, 0xE0, 0x50, 0x01, 0, 0, 0, 0, 0]
for size in [65, 353]:
    buf = bytes(payload + [0] * (size - len(payload)))
    n = dev.write(buf)
    print(f"write size={size}: n={n}  err={dev.error()!r}")

for size in [65, 353]:
    buf = bytes(payload + [0] * (size - len(payload)))
    try:
        n = dev.send_feature_report(buf)
        print(f"feature size={size}: n={n}  err={dev.error()!r}")
    except Exception as e:
        print(f"feature size={size}: raised {e!r}")

dev.close()
