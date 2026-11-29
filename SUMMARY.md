# L-Connect 3 + RGB-sync — projektsammanfattning

Startat 2026-11-28. Mål: styra all RGB-hårdvara i datorn från ett eget Python-script, med möjlighet att köra på Linux.

## Hårdvara

| Kategori | Modell | VID:PID | Hur den styrs |
|---|---|---|---|
| Fläkt-controller | Lian Li UNI FAN SL v1.8 | `0cf2:a100` | HID direkt (reversad) ELLER OpenRGB |
| RAM | Corsair (modell okänd) | SMBus | OpenRGB (inte rimligt att reversa — flera veckors arbete) |
| Mus | NOS M650 | `05ac:0256` (Apple VID — klon) | Egen app `Gaming Mouse 3.0.exe` är native binary, flera dagars reverse |
| Tangentbord | NOS (okänd modell) | `05ac:0256` samma | Ingen egen app — troligen hårdvarucyklar, kan ej styras |
| G HUB virtual kbd | Logitech | `046d:c232` | G HUB:s virtuella device, inte en fysisk produkt |

## Vad som är gjort

### 1. Reverse engineering av L-Connect 3
- L-Connect 3 ligger i `C:\Program Files\L-Connect 3`.
- Visade sig vara **Electron + Node.js + node-hid** (inte .NET som först antogs).
- `app.asar` uppackad till `C:\Dev\L-Connect3-RE\app\`.
- JS prettifierad: `app/background.pretty.js` (main-process) och `app/js/app.pretty.js` (renderer med HID-logiken).
- Hela SL v1.8-protokollet dokumenterat i [HID-PROTOCOL.md](HID-PROTOCOL.md).

### 2. Python-prototyp (verifierad på hårdvara)
- [lconnect3_prototype.py](lconnect3_prototype.py) sätter statisk färg på SL v1.8 via `hidapi`.
- Verifierat 2026-11-28: alla fläktar lyste lila efter körning.
- Nyckelupptäckter under reversingen:
  - Report-ID = **`0xE0`** (inte 0x00 som först försöktes).
  - OutputReportByteLength = **353 bytes** (hidapi pad:ar själv).
  - Färg-wire-ordning är **RBG** (G och B bytta), inte RGB.
  - Strömclamp: R+G+B ≤ 459 per LED.
  - Static color kräver **både** color-data-paket **och** effect-paket med `modeIndex=1` — utan effect ignoreras färgen.

### 3. Linux-portning
- [LINUX.md](LINUX.md) — koden är redan portabel; bara udev-regel för VID `0cf2` behövs.
- Arch-test pågår: user testade OpenRGB på Arch, hittade inte SL v1.8. Rekommendation: udev-fixen `SUBSYSTEMS=="usb", ATTRS{idVendor}=="0cf2", MODE="0666"`, eller `openrgb-git` från AUR om paketet är för gammalt.

### 4. Sync av allt via OpenRGB
- Reversa Corsair RAM, NOS-mus osv själva = inte värt det (veckor av jobb, krånglig SMBus-access, modell-specifikt).
- OpenRGB stödjer redan 99% av marknaden.
- [set_all.py](set_all.py) — CLI: sätter hex-färg på alla OpenRGB-devices.
- [color_picker.py](color_picker.py) — tkinter-dialog → välj färg → allt byter färg samtidigt. Växlar också alla devices till Direct/Static-mode först så Rainbow-modes inte överrider.
- Kräver: `pip install openrgb-python` + OpenRGB med *Settings → "Start Server"* bockad.

## Status (2026-11-29)

- ✅ L-Connect 3-protokoll verifierat på hårdvara.
- ✅ Python-prototyp fungerar på Windows.
- ✅ **Full sync fungerar** via `color_picker.py`: SL-fläktar (direkt HID) + Corsair RAM + GPU + VSG keyboard + mus + moderkort (via OpenRGB).
- ⏳ Linux-portning: inte testad på Arch än.

## Setup-gotchas (lärt sig hårt 2026-11-29)

- **PawnIO måste installeras** (från [pawnio.eu](https://pawnio.eu)) för SMBus-access → krävs för RAM + GPU + moderkort.
- **Corsair-driver måste disablas** — annars blockerar den SMBus:
  ```powershell
  sc.exe config CorsairLLAccess<...suffix> start= disabled
  sc.exe stop CorsairLLAccess<...suffix>
  ```
  Hitta exakt namn med: `sc.exe query type=driver | Select-String Corsair`
- **Corsair-tjänster måste disablas**: `CorsairCpuIdService`, `CorsairDeviceControlService`, `CorsairDeviceListerService`, `iCUEUpdateService`.
- **OpenRGB måste köras som admin** — annars ingen SMBus-access.
- **Starta OpenRGB med**: `--server --noautoconnect` (utan auto-connect, så servern är på utan att den försöker styra devices).
- **Reboot behövs** efter PawnIO-install + Corsair-disable så driverna är i rätt state.
- **OpenRGB:s Lian Li-plugin krockar med vår direkta HID** — den försätter controllern i ett `ERROR_GEN_FAILURE`-state som kräver power-cycle. Lösning: disable `Lian Li Uni Hub - SL` i `OpenRGB.json` under `Detectors.detectors`.
  - **Varning**: OpenRGB skriver över settings vid avslut. Bästa vägen är via GUI: *Settings → Supported Devices → unchecka Lian Li Uni Hub - SL*. Men även den kan resettas efter reboot — color_picker.py filtrerar bort Lian Li på namn istället, så det funkar även om detectorn är på.

## Nästa steg (om du vill fortsätta)

1. Installera OpenRGB på Windows + starta med server → kör `color_picker.py`.
2. När du är på Arch: fixa udev-regeln, kör `openrgb-git`, verifiera att SL v1.8 hittas.
3. Lägg till presets (favoriter) eller hotkey-stöd i `color_picker.py` om det behövs.
4. Om något Corsair-RAM eller NOS-device **inte** stöds av OpenRGB: hands-on reverse per device.

## Varningar

- Stäng iCUE (Corsair) innan OpenRGB körs — annars krockar de på SMBus.
- Stäng L-Connect 3 (+ `L-Connect-Service`, `L-Connect-Service-Watcher`-processer) innan direkt-HID-script används, annars låser den handle:t.
- NOS-tangentbordet har troligen ingen mjukvarustyrbar RGB alls.

## Filer i detta projekt

- `HID-PROTOCOL.md` — fullständigt L-Connect-protokoll.
- `LINUX.md` — Linux-setup.
- `lconnect3_prototype.py` — direkt HID till SL v1.8.
- `set_all.py` — OpenRGB CLI: en färg på allt.
- `color_picker.py` — OpenRGB GUI-färgväljare: en färg på allt.
- `caps.py`, `diag.py`, `find_report_size.py`, `probe.py` — verktyg från reverse-fasen, kan slängas.
- `app/` — uppackad L-Connect 3 (99 MB, referens).
