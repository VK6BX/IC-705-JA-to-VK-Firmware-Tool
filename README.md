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

### 3. Non-Invasive RF Sniffer Proof (`LMX2571` `RFoutRx` vs. `RFoutTx` SPI Lock)
To confirm whether `IC901` (`STM32L051R8H6` Sub-CPU) was merely muting downstream PA switch lines (`VTXS` / `UTXS`) or keeping the `LMX2571` synthesizer (`IC201`) locked in Receive mode above `146.000 MHz`, we monitored the `LMX2571` local oscillator with a sensitive receiver placed near the IC-705:

* **Receive Mode (`145.x MHz` & `146.x MHz`):** On VHF receive, `LMX2571` (`RFoutRx`, pin 16) uses coarse 1 MHz high-side injection steps (`f_coarse + 38.85 MHz` first IF), producing an easily detectable LO carrier at **`184.35 MHz`** across the `145.0–145.999 MHz` range and **`185.35 MHz`** across the `146.0–146.999 MHz` range.
* **Valid Transmit (`145.500 MHz`):** Keying PTT immediately shuts off the **`184.35 MHz`** RX LO as `IC901` commands `LMX2571` over SPI to switch from `RFoutRx` (pin 16) to `RFoutTx` (pin 17).
* **Inhibited Transmit (`146.500 MHz`):** Keying PTT leaves the **`185.35 MHz`** RX LO running continuously while `RFoutTx` (`146.500 MHz`) never turns on—confirming `IC901` blocks the SPI transmit-switch command to `LMX2571` above `146.000 MHz` (so a hardware `VTXS`/`UTXS` gate override cannot enable TX without reprogramming or replacing `IC901`).
