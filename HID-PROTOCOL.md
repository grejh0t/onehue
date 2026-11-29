# L-Connect 3 HID-protokoll (SL v1.8, VID 0cf2 PID a100)

Källa: `app/js/app.pretty.js` (uppackad från `app.asar`), extraherat 2026-11-28. Statiska färger **verifierade** mot riktig hårdvara 2026-11-28.

- **Transport:** HID output report.
- **Report-ID:** `0xE0` (byten som alla paket börjar med).
- **OutputReportByteLength:** 353 (hidapi pad:ar själv — skicka bara paketets faktiska bytes).
- **FeatureReportByteLength:** 11. **InputReportByteLength:** 65.
- **Device path:** interface_number=1 (MI_01), usage_page=0xFF72, usage=0x00A1.
- **Att måla statisk färg kräver TRE paket per ring:** prepare + color-data + effect (med `modeIndex=1`). Utan effektpaketet ignoreras färgdatan.

## Råa paket som hittats

| Paket (decimal) | Hex | Trolig betydelse |
|---|---|---|
| `[224, 16, 51, 0, 1, 2, 3, 8]` | `E0 10 33 00 01 02 03 08` | Road-ordning? (`getRoadSortCmd`) |
| `[224, 16, 52, 0, 0, 0, 0]` | `E0 10 34 ...` | LED-config |
| `[224, 16, 67, 0, 0, 0]` | `E0 10 43 00 00 00` | Sync av |
| `[224, 16, 67, 1, 0, 0]` | `E0 10 43 01 00 00` | Sync på |
| `[224, 16, 99]` | `E0 10 63` | ? (effekt-trigger) |
| `[224, 32]` | `E0 20` | ? |
| `[224, 48]` / `[224, 49]` | `E0 30` / `E0 31` | ? |
| `[224, 80, 0, 0, 0, 0, 0, 0]` | `E0 50 00 ...` | Reset/stop |
| `[224, 80, 1, 0, 0, 0, 0, 0]` | `E0 50 01 ...` | VERSION_CHECK |
| `[224, 85, 5, 0]` | `E0 55 05 00` | ? (keep-alive?) |
| `[224, 96]` | `E0 60` | ? |

Dessutom byggs dessa dynamiskt (se funktionerna nedan):
`E0 10 40 <road_id> <led_count> 00 00` följt av färgdata.

## Kommandobyggande funktioner (grep'a i `app.pretty.js`)

- `getFanControllerCmd()` — rad 1386, 3529, 4951, 8042 (en per controller-typ: SL v1, SL v2/AL, SL-Infinity, Strimer)
- `getFanControllerEffectCmd()` — rad 1392
- `getFanRoadLedCmd(roadIndex, forceStatic)` — LED-färger för en "road" (fläktkedja)
- `getFanRoadLedCmdByLightMode` / `getFanRoadLedCmdByStatic` / `getFanRoadLedCmdForM`
- `getFanRoadPositionLedCmd(road, position, syncMode)` — position = OUTER/INNER/ALL
- `getFanRoadEffectCmd(byte, roadIndex)` — effekt-paket (hastighet, riktning)
- `getFanRpmCmdData(roadIndex, data)` — fläktvarvtal
- `getRoadSortCmd()` — road-ordning
- `getSLInfControllerCmd(road, position)` — SL Infinity-specifik
- `getStrimerControllerCmd()` / `getStrimerEndCmd()` / `getStrimerRoadLedCmd` / `getStrimerLineLedCmdByLightMode` — Strimer Plus
- `getSyncModeLedCmd` — sync-läge
- `getLedColorData(road, isInner, mode)` — bygger färgbufferten
- `getLedEffectData(road, isInner, mode)` — bygger effekt-metadata

## Controller-typer

Konstantgrupp `E["b"]` (sökbar): `AL_FAN`, SL_FAN, SL_INFINITY, STRIMER (fler finns).

## Färg-encoding (`o["l"]` = funktion `m` i modul `0f7a`, rad 433)

```js
function encodeColor([R, G, B]) {
    const sum = R + G + B;
    const n = sum > 459 ? 459 / sum : 1;
    return [Math.floor(R * n), Math.floor(B * n), Math.floor(G * n)];
}
```

- **Wire-ordning: R, B, G** (G och B är bytta — inte vanlig RGB!).
- **Strömbudget: R+G+B ≤ 459.** Överskrids gränsen skalas alla tre kanaler ner. Vit `[255,255,255]` → `[153,153,153]` på wire.
- Granne `h` (modul-export `"m"`) är samma men med gräns **390** — sannolikt för SL-Infinity.

## Komplett sekvens för statisk färg på en ring

```
1) E0 10 40 <road_id> <light_count> 00 00
2) E0 <0x30 + 2*(road-1) + (inner?0:1)> <48 bytes: 16 × [R,B,G] efter clamp+brightness>
```

Tomma slots fylls med `[0,0,0]`. `adjectColorByBrightness` multiplicerar hela bufferten efter clamp.

## Effektpaket (`getLedEffectData`, rad 1265) — 6 bytes

```
[ 0xE0,
  0x10 + 2*(road_id-1) + (inner?0:1),    // 0x10/0x11 road 1, 0x12/0x13 road 2, osv. Sync → 0x10/0x11.
  modeIndex,                              // numeriskt ID för effekt
  ((50 - speed_pct) / 25) mod 256,        // 5 steg: 50→0, 25→1, 0→2, 75→255, 100→254
  max(0, direction_ui - 1),               // 0-indexerad
  brightness == 0 ? 8 : (100 - brightness_pct) / 25 ]
```

## Statiska varianter (SL-fläkt = 8 inner + 12 outer LED per fläkt)

- **`getInnerStaticColorData`** (rad 1281): header `[0xE0, 0x30+2*(road-1)]`, 8 kopior av fläkt-färgen per fläkt.
- **`getOuterStaticColorData`** (rad 1290): 12 kopior per fläkt.
- **`getOuterStaticColorfulData`** (rad 1271): 4 färger × 3 LED per färg per fläkt (kvadranter).

## Fläktvarvtal (`getFanRpmCmdData`, rad 1262) — 4 bytes

```
[ 0xE0, 0x20 + (road_id - 1), 0x00, pwm_pct ]
```

- Byte 1: `0x20`/`0x21`/`0x22`/`0x23` för road 1–4.
- Byte 3: PWM 0–100.

Vissa controller-klasser (rad 3400, 4833) tar istället RPM från UI:t och räknar om med fläktstorlekens `maxRpm` innan sändning: `pct = floor(100 * rpm / maxRpm)`. Paketstrukturen är densamma.

## Effekt-tabell (`modeIndex` → namn)

Flera definitioner finns — vissa namn återkommer med olika index för olika controller-typer (SL v1, SL v2/AL, SL-Infinity, Strimer). För SL v1.8 är block 1–8 + 24–42 det som gäller för UNI FAN SL.

### Klassiska (1–8)
| Idx | Namn |
|---|---|
| 1 | Static Color |
| 2 | Breathing |
| 4 | Rainbow Morph |
| 5 | Rainbow |
| 6 | Breathing Rainbow |
| 8 | Meteor Rainbow |

### Fan-effekter (24–42)
| Idx | Namn | Idx | Namn |
|---|---|---|---|
| 24 | Color Cycle | 34 | Voice |
| 25 | Meteor | 35 | Mixing |
| 26 | Runway | 36 | Stack |
| 27 | Mop up | 37 | Tide |
| 28 | Ping-Pong-Strimer | 38 | Scan |
| 29 | Lottery | 39 | Pac-Man |
| 30 | Wave | 40 | Rainbow |
| 31 | Spring | 41 | Twinkle |
| 32 | Tail Chasing | 42 | Contest |
| 33 | Warning | | |

### AL-controller-block (43–52) — dubletter av 24–38 utan inner/outer
| Idx | Namn | Idx | Namn |
|---|---|---|---|
| 43 | Color Cycle | 48 | Stack |
| 44 | Taichi | 49 | Tide |
| 45 | Warning | 50 | Scan |
| 46 | Voice | 51 | Contest |
| 47 | Mixing | 52 | Scan |

### SL-Infinity / Strimer (53–67)
| Idx | Namn | Idx | Namn |
|---|---|---|---|
| 53 | Rainbow Morph | 61 | Tail Chasing |
| 54 | Tornado | 62 | Mop up |
| 55 | Staggered | 63 | Tornado |
| 56 | Spanning Teacups | 64 | Staggered |
| 57 | Render | 65 | Spanning Teacups |
| 58 | Twinkle | 66 | Electric Current |
| 59 | Wave | 67 | Stack |
| 60 | Spring | | |

### Sync-lägen (68–79)
| Idx | Namn |
|---|---|
| 68 | Scan Sync |
| 69 | Contest Sync |
| 70 | Runway Sync |
| 71 | Mixing Sync |
| 72 | Tide Sync |
| 73 | Wave Sync |
| 74 | Tail Chasing Sync |
| 75 | Spring Sync |
| 76 | Mop up Sync |
| 77 | Heart Beat Runway Sync |
| 78/79 | Electric Current Sync |

## `adjectColorByBrightness` (rad 1299)

Lämnar de 2 första bytesen (headern) orörda, multiplicerar resten med `brightness/100`.

## Nästa steg om reversing behövs

1. Prettifiera är redan gjort — koden går att läsa.
2. `getLedColorData` och `getLedEffectData` är nycklarna — de bygger upp hela ramen med road-id, LED-antal, RGB-bytes, och effekt-parametrar (speed, direction, brightness).
3. För portning till OpenRGB behöver bara `[E0 10 40 road led_count 00 00]` + RGB-bytes implementeras — statiska färger räcker som första version. Effekter kan läggas till sen.
