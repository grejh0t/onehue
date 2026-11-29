"""Läs HID Caps direkt från Windows."""
import ctypes
from ctypes import wintypes, byref, c_void_p, c_ulong, c_ushort
import hid

VID, PID = 0x0CF2, 0xA100
hid_dll = ctypes.windll.hid
k32 = ctypes.windll.kernel32

# Hitta device-path
path = [d for d in hid.enumerate(VID, PID) if d.get("interface_number") == 1][0]["path"]
path_str = path.decode() if isinstance(path, bytes) else path

# Öppna via Windows direkt
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 1
FILE_SHARE_WRITE = 2
OPEN_EXISTING = 3

k32.CreateFileW.restype = wintypes.HANDLE
h = k32.CreateFileW(path_str,
                    GENERIC_READ | GENERIC_WRITE,
                    FILE_SHARE_READ | FILE_SHARE_WRITE,
                    None, OPEN_EXISTING, 0, None)
print(f"handle={h}  err={ctypes.GetLastError()}")

pp = c_void_p()
hid_dll.HidD_GetPreparsedData(h, byref(pp))

class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", c_ushort), ("UsagePage", c_ushort),
        ("InputReportByteLength", c_ushort),
        ("OutputReportByteLength", c_ushort),
        ("FeatureReportByteLength", c_ushort),
        ("Reserved", c_ushort * 17),
        ("NumberLinkCollectionNodes", c_ushort),
        ("NumberInputButtonCaps", c_ushort),
        ("NumberInputValueCaps", c_ushort),
        ("NumberInputDataIndices", c_ushort),
        ("NumberOutputButtonCaps", c_ushort),
        ("NumberOutputValueCaps", c_ushort),
        ("NumberOutputDataIndices", c_ushort),
        ("NumberFeatureButtonCaps", c_ushort),
        ("NumberFeatureValueCaps", c_ushort),
        ("NumberFeatureDataIndices", c_ushort),
    ]

caps = HIDP_CAPS()
hid_dll.HidP_GetCaps(pp, byref(caps))
print(f"UsagePage=0x{caps.UsagePage:04x}  Usage=0x{caps.Usage:04x}")
print(f"InputReportByteLength={caps.InputReportByteLength}")
print(f"OutputReportByteLength={caps.OutputReportByteLength}")
print(f"FeatureReportByteLength={caps.FeatureReportByteLength}")

hid_dll.HidD_FreePreparsedData(pp)
k32.CloseHandle(h)
