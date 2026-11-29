import hid

VID, PID = 0x0CF2, 0xA100
for d in hid.enumerate(VID, PID):
    print(f"iface={d.get('interface_number'):>2}  usage_page=0x{d.get('usage_page',0):04x}  usage=0x{d.get('usage',0):04x}  path={d['path']}")
