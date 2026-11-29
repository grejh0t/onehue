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
