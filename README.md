# Icom IC-705 (Japanese Domestic `JA` → Australian `VK` / Export) Firmware Patcher & Hardware Findings

This repository provides a standalone Python tool (`patch_bi1bif_j140_to_vk.py`) and complete hardware/firmware documentation for adapting a **Japanese-market (`JA`) Icom IC-705** for Australian (`VK`) / Region 1 operation while running custom [BI1BIF IC-705 Firmware](https://github.io) releases (FT8/FT4, APRS, SSTV, FreeDV, CW).

---

## Key Technical Findings (Hardware vs. Firmware Architecture)

Through binary disassembly of `705J140.dat` / `705E140.dat` and physical testing on a Japanese IC-705 PCB, we verified the exact division of control between the **Main CPU (`IC701`, Renesas RZ/A1H)** and the **Sub-CPU (`IC901`, STM32L051R8H6)**:

### 1. What Works (Full Wideband HF, 6m, 25 kHz VHF Steps & BI1BIF Features)
* **Main CPU (`IC701`) Unlock (`patch_bi1bif_j140_to_vk.py`):**
  * Stock `705J140.dat` hardcodes `Region 0` (Japan) in `0x200984A0` (`mov r0, #0; bx lr`) and leaves the Region 1/2/3 tables blank—meaning stock `705J140.dat` remains locked to Japanese HF bands even after diode modifications.
  * Patching `0x200984A0` to select **Region 1 (`US/VK`)**, routing the TX table pointers (`0x20300848`, `0x20099214`) to the built-in wideband TX table (`0x20300F54` in `v1.10.0`), expanding the secondary RX/band-edge ceiling (`0x2030079C`, `0x203007A4`), and bypassing the `0x200988AC` clamp unlocks **full wideband HF (`1.8–30 MHz`, e.g. `13.9–14.5 MHz` on 20m)**, **6m (`50–54 MHz`)**, **25 kHz VHF tuning steps**, and **auto-repeater offsets** on top of any BI1BIF `J140` release.
* **Bootloader Model Verification (`-J00` vs `-E00`):**
  * The untouched 64 KB factory bootloader verifies the `4.52-J00` model string in both the `.dat` header and the decompressed Main CPU image, and rejects `E140` images with `Illegal Data`. Starting from BI1BIF's `J140` build preserves `-J00` compatibility and `AB17` dual-boot fallback.

### 2. Confirmed Hardware Finding: Sub-CPU (`IC901`) 146 MHz / 440 MHz Lock
* **Diode Matrix (`D921–D944`) Behavior:**
  * On `MAIN UNIT` bottom view (`H75–H85, V55`), the `D921–D944` diode matrix (`IMR0–IMR2` / `IMS0–IMS7`) connects directly to `IC901` (`STM32L051R8H6`).
  * Removing the standard 4 Japanese wideband diodes (**`D921, D922, D923, D935`**) unmutes `IC901` PA bias across **HF (`1.8–30 MHz`)** and **6m (`50–54 MHz`)**.
  * Physical testing proved that reconfiguring the matrix to match a `#12 [USA]` + MARS board (**`D921, D932, D935` open; `D922, D923, D924, D928` populated**) does **not** unlock RF output above **146.000 MHz** (2m) or **440.000 MHz** (70cm).
  * Above `146.000 MHz` and `440.000 MHz`, the unlocked Main CPU asserts `TXS` (causing drain current `Id` to rise from `0.0 A` to `~0.3 A` LDMOS idling bias and turning the TX LED red), **but `IC901` (`STM32L051R8H6`) withholds `LMX2571` `RFoutTx` (pin 17) and `VTXS`/`UTXS`**.
  * Because `Group C` (the Sub-CPU `.dat` payload) is byte-identical between `705J140.dat` and `705E140.dat` and `IC901` is factory read-protected (`RDP`), the `146.000 MHz` and `440.000 MHz` upper TX limits are enforced inside `IC901`'s factory-programmed Data EEPROM / OTP memory.
  * **Recommendation for Japanese (`JA`) Units:** Only remove **`D921, D922, D923, D935`**—do not risk soldering `D924` or removing `D932`.

---

## Diode Matrix Summary (`MAIN UNIT` Bottom View, `H75–H85, V55`)

| Row (Sense Line) | Factory `JA` Layout | Recommended `JA` Wideband HF/6m Layout |
| :--- | :--- | :--- |
| Top Row (`IMR2`) | `D938, D939, D940` populated | `D938, D939, D940` populated (No change) |
| Middle Row (`IMR1`) | `D930, D932–D936` populated | `D930, D932, D933, D934, D936` (**Remove `D935`**) |
| Bottom Row (`IMR0`) | `D921, D922, D923, D928` populated | `D928` populated (**Remove `D921, D922, D923`**) |

---

## Usage (`patch_bi1bif_j140_to_vk.py`)

### Prerequisites
* Python 3.8+ (standard library only, no third-party `pip` packages required).
* Your own unmodified stock Icom **`705J140.dat`** firmware file (not included in this repository).
* A BI1BIF **`J140`** release ZIP converted from your stock `705J140.dat` via [BI1BIF's IC-705 Firmware Converter](https://github.io).

### 1. Build Staged SD Card Folders
```bash
py patch_bi1bif_j140_to_vk.py IC-705-J140-v1.10.0-Install.zip ./705J140.dat ./SD_STAGED
```
This creates two staged folders inside `SD_STAGED/`:
1. `SD_STAGED/STEP1_STOCK_705J140/IC-705/705J140.dat`
2. `SD_STAGED/STEP2_BI1BIF_VK/IC-705/705J140_BI1BIF_VK.dat` (plus companion `.BIN`, `APP`, and `LANG` directories)

### 2. Flashing Order on the IC-705 (Important for `AB17` Dual-Boot & EEPROM Stability)
1. **Flash Stock `705J140.dat` First:** Copy `STEP1_STOCK_705J140/IC-705/705J140.dat` to your microSD card (`IC-705/`), run **MENU → SET → SD Card → Firmware Update**, and perform an **All Reset** (**MENU → SET → Others → Reset → All Reset**). This places clean stock `1.40` in the `AB17` fallback slot.
2. **Flash Patched BI1BIF Build Second:** Remove `705J140.dat` from the SD card, copy the entire contents of `STEP2_BI1BIF_VK/IC-705/` into `IC-705/`, run **Firmware Update**, and perform one **All Reset** after reboot so the EEPROM band-stacking and TX tables initialize cleanly.

---

## Acknowledgements & Licence
* **Upstream Firmware Tools:** `tools/decode_705_main.py`, `tools/firmware_scan.py`, and `tools/splice_repack.py` originate from the open-source [BI1BIF IC-705 Firmware](https://github.com) / SQ6EMM reverse-engineering toolchain (MIT License).
* **Regulatory Notice:** Amateur radio operators are responsible for ensuring all transmissions comply with their local licensing authority (e.g., Australian ACMA Amateur Licence conditions).

### 3. Spectrum Analyzer & RF Sniffer Findings (`38.85 MHz` `TXIFS`, `LMX2571` LO & `IC352`)
Using a spectrum analyzer with a pickup loop mounted to the side of the IC-705 on the clean `patch_bi1bif_j140_to_vk.py` build, we verified the exact signal state when keying PTT above `146.000 MHz` (`146.500 MHz`):

* **Baseband IF (`38.850 MHz` `TXIFS`) — PRESENT:** Keying PTT at `146.500 MHz` produces a full-level `38.850 MHz` modulated IF carrier on the spectrum analyzer (matching `145.500 MHz` TX; front-panel RF Power scaling acts downstream via ALC/PA gain rather than attenuating `TXIFS`), and the LCD TX spectrum scope displays normal baseband modulation.
* **Coarse 1 MHz Local Oscillator (`LMX2571` Pin 16 `RFoutRx`) — PRESENT:** `LMX2571` (`IC201`, pin 17 `RFoutTx` is NC on `RF UNIT 2/3`) generates a fixed high-side LO at the center of each 1 MHz block (`f_block_center + 38.85 MHz`) continuously in both RX and TX (`184.350 MHz` for `145.0–145.999 MHz`; `185.350 MHz` for `146.0–146.999 MHz`).
* **PA Idling Bias (`TXS`) — ACTIVE:** Main PA bias control `TXS` asserts (`+3.3 V`), increasing drain current `Id` from `0.0 A` to `~0.3 A`.
* **Upconverted Output (`146.500 MHz` out of `IC352`) — ABSENT:** Zero signal appears at `146.500 MHz` out of bidirectional mixer `IC352` (`ADE-2+`), proving `IC901` (`STM32L051R8H6` Sub-CPU) withholds one or more TX switch/bias lines (`TXIFS` on `IC351`, `VUTXFS`/`VTXFS`/`UTXFS`, or `VTXS`/`UTXS`) when `freq > 146.000 MHz` or `> 440.000 MHz`.

### 4. Next Bench Diagnostic & Hardware Override Roadmap
1. **Logic Analyzer Capture of `MC74HC4094` Shift Registers (`MAIN UNIT` Top View, `H115–H130, V12–V18`):**
   * Tap **`EP62` (`MCK`)**, **`EP60` (`MDAT`)**, **`EP59` (`RFSTB` — 40-bit `RF UNIT` chain `IC152–IC156`)**, and **`EP64` (`PASTB` — 24-bit `PA-A UNIT` chain `IC601–IC603`)** on the `MAIN UNIT` top side (exposed immediately under the first 6-screw shield plate).
   * Compare the 5-byte (`40-bit`) `RFSTB` burst and 3-byte (`24-bit`) `PASTB` burst captured on **`145.500 MHz` TX** vs. **`146.500 MHz` TX** (plus `VTXS` at `EP56` / `UTXS` at `EP54`) to identify every bit `IC901` leaves in Receive state.
2. **Hardware Switch Override or `IC901` Bootloader Extraction:**
   * Because both `38.850 MHz` `TXIFS` and the `185.350+ MHz` `LMX2571` LO are already running, a hardware override asserting the missing `MC74HC4094` TX bits / `VTXS`/`UTXS` when `TXS == 1` on VHF/UHF (or extracting/transplanting `IC901` `STM32L051R8H6`) will route `TXIFS` through `IC352` to the PA.
