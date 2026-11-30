# Linux-port (Arch)

Scripten (`lconnect3_prototype.py`, `color_picker.py`, `set_all.py`) kör oförändrade på Linux. Här är hela setupen.

## 1. Paket

```sh
sudo pacman -S openrgb python-hidapi python-openrgb
# om python-openrgb saknas i repo:
pip install --user openrgb-python
```

## 2. Lian Li SL-fläktar (udev, så vårt direkta HID funkar som vanlig user)

```sh
echo 'SUBSYSTEMS=="usb", ATTRS{idVendor}=="0cf2", MODE="0666"' | sudo tee /etc/udev/rules.d/60-lianli.rules
sudo udevadm control --reload && sudo udevadm trigger
```

Koppla ur/i USB-kabeln till controllern så den tar den nya regeln.

## 3. Corsair RAM (SMBus-access)

```sh
# Ladda i2c-dev-modulen vid varje boot
echo 'i2c-dev' | sudo tee /etc/modules-load.d/i2c-dev.conf
sudo modprobe i2c-dev

# Lägg till din user i i2c-gruppen
sudo usermod -aG i2c $USER
```

Logga ut + in så gruppen gäller.

**Ingen motsvarighet till PawnIO på Linux** — SMBus på Linux är standardkärnan + i2c-dev. Inga separata drivers.

**Ingen Corsair-tjänst att disabla** — iCUE finns inte för Linux.

## 4. VSG Mintaka tangentbord + NOS-mus (HID)

Samma udev-mönster, men VID är annan — kör `lsusb` och hitta rader för tangentbord+mus, lägg till en rad per VID:

```sh
echo 'SUBSYSTEMS=="usb", ATTRS{idVendor}=="<vid>", MODE="0666"' | sudo tee -a /etc/udev/rules.d/60-rgb.rules
```

## 5. Starta OpenRGB med server

```sh
openrgb --server --noautoconnect &
```

Eller installera som systemd-tjänst (OpenRGB-paketet har färdig .service-fil):

```sh
systemctl --user enable --now openrgb
```

## 6. Kör

```sh
python ~/L-Connect3-RE/color_picker.py
```

## 7. Disable Lian Li-plugin i OpenRGB (så vår direkta HID inte krockar)

Samma trick som på Windows — `~/.config/OpenRGB/OpenRGB.json`:

```sh
python -c "
import json, pathlib
p = pathlib.Path.home() / '.config' / 'OpenRGB' / 'OpenRGB.json'
cfg = json.loads(p.read_text())
cfg['Detectors']['detectors']['Lian Li Uni Hub - SL'] = False
p.write_text(json.dumps(cfg, indent=4))
"
```

Stäng OpenRGB först. Starta om efter.

## Om RAM inte dyker upp

```sh
# Verifiera i2c-adaptrar
sudo i2cdetect -l
# Scanna första SMBus-adaptern (Corsair sitter på 0x58-0x5f)
sudo i2cdetect -y 0
```

Om adressrader `58`-`5f` inte visar något är SMBus inte kopplad till RAM-slottarna i BIOS. Kolla moderkort-BIOS för "SMBus for DRAM" eller liknande.

## Felmeddelanden

| Symptom | Fix |
|---|---|
| `openrgb` ser inte Lian Li | udev-regel saknas eller nätverk-reload — se avsnitt 2 |
| `openrgb` ser inte RAM | i2c-dev inte laddad, eller user inte i i2c-group — se avsnitt 3 |
| `hidapi.enumerate()` tomt | udev gäller inte än → koppla ur/i USB |
| Fläktar flimrar vid OpenRGB-start | OpenRGB:s Lian Li-plugin är på och krockar — se avsnitt 7 |

## Omarchy: all RGB + Kraken LCD följer temat

Testat på Omarchy (Arch, Hyprland) 2026-11-30: SL-fläktar, 2× Corsair Vengeance RGB Pro SL, RTX 3070 Ti, X570S AERO G, mus, VSG Mintaka och NZXT Kraken Z-LCD.

| Fil | Vad |
|---|---|
| `rgb_sync.py` | Sätter temats accentfärg (LED-justerad) på allt: SL-fläktar direkt via hidraw, resten via OpenRGB-servern. `--status` ger tillstånd + palett som JSON. |
| `kraken_lcd.py` | Temats bakgrundsbild, mittbeskuren till 320×320 med accentring, till Kraken Z-LCD via liquidctl. |
| `hooks/theme-set`, `hooks/post-boot` | Omarchy-hooks: kör båda i följd vid temabyte och inloggning. |
| `omarchy-plugin/grejh0t.rgb-sync/` | Bar-widget: följ tema av/på, temapalett, av, synka. |
| `linux/` | udev-regel för Kraken, OpenRGB user-service, kernelparameter för SMBus. |

```sh
# Python-miljö (inget sudo)
uv venv .venv && uv pip install --python .venv/bin/python hidapi openrgb-python liquidctl

# OpenRGB-server som user-service; stäng av dess egen Lian Li SL-detektor (krockar)
cp linux/openrgb.service ~/.config/systemd/user/ && systemctl --user enable --now openrgb

# Kraken LCD utan root
sudo cp linux/70-nzxt-kraken.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger --action=change --subsystem-match=hidraw

# RAM: Gigabyte-BIOS reserverar SMBus 0xB00 i ACPI → piix4 binder inte utan detta (kräver omstart)
sudo cp linux/50-openrgb-smbus.conf /etc/limine-entry-tool.d/ && sudo limine-update

# Hooks + plugin
omarchy hook install theme-set hooks/theme-set
omarchy hook install post-boot hooks/post-boot
cp -r omarchy-plugin/grejh0t.rgb-sync ~/.config/omarchy/plugins/ && omarchy bar put grejh0t.rgb-sync
```

Viktigt om SL-controllern på Linux:

- **353-byte-paket.** Output-rapport `0xE0` är 352 databytes + report-ID. Windows-hidapi pad:ar själv, Linux hidraw gör det inte, och för korta paket ignoreras.
- **40 ms mellan paket**, samma takt som L-Connect. Utan paus dränks den interna USB2-hubbens transaction translator (`clear tt ... error -71`), och hela hubben, inklusive Krakenen, kopplas bort.
- Theme-accenter är ofta gråaktiga och blir vita på LED. Därför höjs mättnaden (`--raw` stänger av det).
