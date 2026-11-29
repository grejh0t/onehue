# L-Connect3-RE

Reverse-engineering av Lian Li L-Connect 3 och ett litet Python-verktyg för att sync:a all RGB i datorn från en färgväljare — SL-fläktar, Corsair RAM, GPU, tangentbord, mus och moderkort.

## Vad finns här

- [HID-PROTOCOL.md](HID-PROTOCOL.md) — Lian Li UNI FAN SL v1.8:s HID-protokoll, verifierat på hårdvara.
- [SUMMARY.md](SUMMARY.md) — projektsammanfattning + setup-gotchas.
- [LINUX.md](LINUX.md) — Linux-port-guide (Arch).
- [`lconnect3_prototype.py`](lconnect3_prototype.py) — minimal Python-prototyp som sätter statisk färg på SL-controllern direkt via `hidapi`.
- [`color_picker.py`](color_picker.py) — tkinter-dialog som sync:ar allt via OpenRGB + SL-fläktarna direkt.
- [`set_all.py`](set_all.py) — CLI-variant: `python set_all.py 8000C0`.
- [`list_devices.py`](list_devices.py), [`debug_colors.py`](debug_colors.py), [`caps.py`](caps.py), [`probe.py`](probe.py), [`find_report_size.py`](find_report_size.py), [`diag.py`](diag.py) — verktyg från reverse-fasen.

## Setup

Se [SUMMARY.md](SUMMARY.md) (Windows) eller [LINUX.md](LINUX.md) (Arch).

## Licens / disclaimer

Bara publicerat eget arbete — HID-protokoll-dokumentation och Python-kod. **Lian Lis egen L-Connect 3-kod är INTE med** (`app/`-mappen är ignorerad i `.gitignore`). Reverse-engineering för interop är lagligt i de flesta jurisdiktioner, men vidaredistribution av originalkoden är det inte.
