# IC-705 (JA -> VK / Export) Engineering Archive & Session Notes
**Date:** 2026-12-24 | **Callsign / Repo:** VK6BX / IC-705-JA-to-VK-Firmware-Tool

---

## 1. Firmware & Bootloader Architecture (`IC701` vs. `IC901`)

### Main CPU (`IC701`, Renesas RZ/A1H)
* **Model Family Keys (`+0x40` of LZSS-decoded Main Image):**
  * Japanese (`705J140.dat` / `705J141.dat`): `Q70RBTXTFUZ0LTF2` + `SX4075 V4.52-J00`
  * Export (`705E140.dat` / `705E141.dat`): `JEBA88IP1BQAY3AV` + `SX4075 V4.52-E00`
  * Universal internal constant in compare function: `7UY80CILDA8G3JO2`
* **SD Card Updater Behavior (`FUN_2006c7c8`):**
  * Compares the incoming `.dat` model key at `+0x40` against the currently running firmware's key at RAM `0x20005040`.
  * When the radio's Sub-CPU reports a version string with `'J'` at index 5 (`1.20-J00`), the J updater skips comparing header bytes `0x14..0x1B` and writes Group A (including flash slot `0x262000`) directly to flash.
  * SD card firmware filenames must be **<= 23 characters** before `.dat` or the IC-705 menu will not list them.
* **BI1BIF `0x262000` Memory Map Warning:**
  * Stock `705J140.dat` leaves flash `0x262000..0x272000` empty (`0x00` header + `0xFF` padding).
  * **BI1BIF J140 (`v1.10.0`)** uses `0x262000..0x266DF0` for custom assets/fonts—never inject a Sub-CPU payload into `0x262000` on top of a BI1BIF J140 image.

### Sub-CPU (`IC901`, STM32L051R8H6)
* **Payload Structure in `705E140.dat`:**
  * `aux1` (`d1 = 0x380` = 896 bytes, compressed `s1 = 0x3AB`): RAM flash-programmer stub (entry `0x200002B1`, no region checks).
  * `aux2` (`d2 = 0x10000` = 65,536 bytes, compressed `s2 = 0x4A33`): Full STM32L051 flash image (`0x08000000..0x0800FFFF`).
    * `0x0000..0x1FFF`: 8 KB Boot Block (`"0.00-000"` at `0x0EF8`, `"CTCSS AGC"` at `0x0F04`, `"Icom Inc"` at `0x0F4C`).
    * `0x2000..0xFFFF`: Sub-CPU Application (`"1.20-E00"` at offset `0x4E5C`).
    * Tail pointers (`0xFFF0..0xFFFF`): `00000000` | `0x08000EF8` | `0x08004E5C` | `0x08000F4C`.
* **Why `IC901` Blocks >146 MHz and >440 MHz on JA Radios:**
  * `IC901` runs Japanese firmware `1.20-J00` and is factory read-protected (`RDP`) over SWD.
  * When PTT is keyed at `146.500 MHz` or `445.000 MHz`, the unlocked Main CPU (`patch_bi1bif_j140_to_vk.py`) sends the exact same TX commands and shift-register bitmasks as in-band, and `IC901` raises `TXS` (`PC6`), **but `IC901` withholds `VTXS` (`PC7`) above 146.0 MHz and `UTXS` (`PC8`) above 440.0 MHz**.

---

## 2. Two Complete Conversion / Unlock Paths

### Path A: Pure-Firmware Full Conversion (`C:\IC-705-JA-Export-Converter\convert_ja_to_export.py`)
* **How it works:** Takes stock `705E140.dat` and re-keys only its Main CPU `ID_HDR` (`+0x40..+0x5F`) and outer `.dat` header (`0x04..0x0B` = `4.52-J00`, `0x14..0x1B` = `0x00 * 8`) to `-J00`, leaving the entire Export Main CPU, Export Sub-CPU (`Group B` + `0x262000`), DSP, FPGA, and WLAN images untouched (`SD_EXPORT_CONVERT\IC-705\705J140_EXPORT.dat`).
* **Future updates (`--rekey-only`):** `py convert_ja_to_export.py --rekey-only <BI1BIF_E140.zip | 705E141.dat> .\SD_EXPORT_UPDATE` re-keys any future Export release to `-J00` and strips Group B so `IC901` is not rewritten again.
* **Risks (Why we are holding off until verified):**
  1. **Irreversible:** `705J140.dat` has no Sub-CPU image and `IC901` erases `0x2000..0xFFFF` before any stub runs, so `1.20-J00` can never be backed up or restored.
  2. **Untested on physical JA hardware:** `sq6emm/open705` tested JA conversion only on QEMU (no real JA `IC901` boot block has been dumped yet).
  3. **Recovery requirement if JA boot block fails rewrite:** If `IC901` erases `0x2000..0xFFFF` and then fails to write `0x0000..0x1FFF` (e.g., if `WRP` is set or power drops during the ~3 s rewrite), `IC901` must be recovered via internal `CP901` 8-pin UART (`BOOT0` + 3.3 V USB-UART). Always connect **both a charged BP-272 battery and 13.8 V DC** if ever flashing `IC901`.

### Path B: 100% Reversible Hardware Gate (`SN74LVC2G08` Dual AND Gate — Zero Risk to `IC901`)
* **Service Manual (`S-15707XZ-C1`) Exact Signal Trace:**
  * `IC901` (`MAIN UNIT 7/8`, p. 177):
    * `PC6` -> `R905` (22 ohm) -> `TXS` -> `EP58` -> `J51` -> `PA-A UNIT J101`
    * `PC7` -> `R906` (22 ohm) -> `VTXS` -> `EP56` -> `J51` -> `PA-A UNIT J101`
    * `PC8` -> `R907` (22 ohm) -> `UTXS` -> `EP54` -> `J51` -> `PA-A UNIT J101`
  * `PA-A UNIT 3/3` (p. 185) & `2/3` (p. 184):
    * `VTXS` (`+3.3 V`) enables `VT5V` (`Q915`/`Q916` VHF driver bias) and `VUT1V` (`Q1071`/`Q1074` VHF PIN-diode T/R switches).
    * `UTXS` (`+3.3 V`) enables `UT5V` (`Q993`/`Q997` UHF driver bias) and `VUT2V` (`Q1072`/`Q1075` UHF PIN-diode T/R switches).
    * `D101` & `D102` (`L1SS400`) OR-combine `VTXS` and `UTXS` into `VUTXS` (`R101` 100k pulldown), which feeds `RF UNIT 3/3` (`Q461`/`Q463`) to power upconverter buffer `IC432` (`BGB741L7ESD`).
* **Main CPU `MC74HC4094` (`IC601` on `PA-A UNIT 1/3`, p. 183) Truth Table:**
  * `IC601` pin 4 (`Q1`) = `VUF1S`, pin 5 (`Q2`) = `VUF2S`, pin 6 (`Q3`) = `VUF3S`:
    * **HF & 6m (`0.03 - 74.799 MHz`):** `VUF1S=0, VUF2S=0, VUF3S=0`
    * **Low-VHF (`74.8 - 108 MHz`):** `VUF1S=1, VUF2S=0, VUF3S=0`
    * **2m VHF (`108 - 200 MHz`, incl. 144-148 MHz):** `VUF1S=0, VUF2S=1, VUF3S=0`
    * **70cm UHF (`400 - 470 MHz`, incl. 430-450 MHz):** `VUF1S=0, VUF2S=0, VUF3S=1`
* **Reversible `SN74LVC2G08` Hookup (Powered from `3R3V` and `GND`):**
  1. Isolate `IC901`'s `PC7` (`VTXS`) and `PC8` (`UTXS`) outputs (lift `EP56` and `EP54` on `MAIN UNIT` or isolate after `J101` on `PA-A UNIT`) so `IC901`'s active-low outputs are never back-driven.
  2. **Gate 1 (2m VHF):** `A1 = TXS`, `B1 = VUF2S` (`IC601` pin 5) -> `Y1` drives `VTXS`.
  3. **Gate 2 (70cm UHF):** `A2 = TXS`, `B2 = VUF3S` (`IC601` pin 6) -> `Y2` drives `UTXS`.

---

## 3. Bench Verification Checklist (Before Any Soldering)

1. **Zero-Contact RF Sniffer Test on `RF UNIT` Top View (p. 157, Grid `H38-H43, V31-V37`):**
   * Hold a small H-field pickup loop ~2-5 mm above `IC352` (`ADE-2+` mixer), `IC361` (`VUTXFS` switch), and `IC431`/`C436` (`VTXFS` switch, immediately before `VUTXS`-gated amplifier `IC432`).
   * Compare `145.500 MHz` TX vs. `146.500 MHz` TX (FM, low power, 50 ohm dummy load): seeing the `146.500 MHz` peak right at `IC431`/`C436` confirms 100% of Main CPU TX logic lines (`TXIFS`, `VUTXFS`, `VTXFS`) are working and `VTXS`/`VUTXS` is the sole missing gate.
2. **Multimeter DC Logic Check:**
   * `MAIN UNIT` top side: `EP58` (`TXS` = `+3.3 V` on TX), `EP56` (`VTXS` = `+3.3 V` at `145.5 MHz` TX, `0.0 V` at `146.5 MHz` TX), `EP54` (`UTXS` = `+3.3 V` at `435 MHz` TX, `0.0 V` at `445 MHz` TX).
   * `PA-A UNIT` top side: `IC601` pin 5 (`VUF2S` = `+3.3 V` across `144-148 MHz`), `IC601` pin 6 (`VUF3S` = `+3.3 V` across `430-450 MHz`).

---

## 4. Workspace Directory Map

* **`C:\IC-705-VK-Builder\`** (GitHub repo `VK6BX/IC-705-JA-to-VK-Firmware-Tool`):
  * `patch_bi1bif_j140_to_vk.py`: Unlocks Main CPU `IC701` Region 1 TX/RX tables, 25 kHz VHF steps, and repeater offsets on BI1BIF J140 builds.
  * `tools\decode_705_main.py`, `tools\firmware_scan.py`, `tools\splice_repack.py`: Icom `.dat` autokey/LZSS decoder and window-aligned repacker.
* **`C:\IC-705-JA-Export-Converter\`** (Self-contained conversion workspace):
  * `convert_ja_to_export.py`: Full `705E140 -> 705J140_EXPORT.dat` converter + `--rekey-only` mode for future Export updates.
  * `705E140.dat`, `705J140.dat`, `tools\*.py`, `SD_EXPORT_CONVERT\IC-705\705J140_EXPORT.dat`.
* **`C:\open705\`** (`sq6emm/open705` open-source reference):
  * `docs\REGIONS.md`, `docs\SUB_BOOTLOADER.md`, `docs\HW_INVENTORY.md`, `sub\subfw\hw.h`, `sub\subfw\board.c`, `tools\dat_aux.py`.

---

## 5. Phase 2: Optional Native `-E00` (`JEBA88IP1BQAY3AV`) Main-CPU Key Conversion

### Why a Second Step Is Needed for Unmodified `705E...dat` Files
* The 64 KB hardware boot stage (`0x000000..0x00FFFF` in `IC704` QSPI flash) is **byte-identical** between `705E141.dat` and `705J141.dat`.
* However, Icom's SD Card updater (`FUN_2006c7c8`) checks the incoming `.dat` file's 16-byte model key (`+0x40` of the LZSS-decoded Main image) against the **currently running firmware's key at RAM `0x20005040`**.
* Because Phase 1 (`705J140_EXPORT.dat`) keeps `Q70RBTXTFUZ0LTF2` (`-J00`) at `+0x40` so the Japanese radio's updater accepts it, `0x20005040` stays `Q70RBTXTFUZ0LTF2`—meaning Icom's built-in updater will refuse raw `705E141.dat` (`JEBA88IP1BQAY3AV`) unless `--rekey-only` is used **or** `IC704` is overwritten once with an `-E00` image.

### Sequence to Permanently Flip the Main CPU Key to `-E00` (`JEBA88IP1BQAY3AV`)
*(Only run this AFTER Phase 1 has already converted `IC901` Sub-CPU to `1.20-E00` and diode matrix `D921-D944` is configured for US+MARS):*

1. **Install J-Keyed `open705` Bootloader (`OPEN705_<ver>_JA.dat`) via Icom SD Update:**
   * Because the radio's running key (`0x20005040`) is still `Q70RBTXTFUZ0LTF2` (`-J00`), Icom's SD updater accepts `OPEN705_<ver>_JA.dat` and writes the `open705` bootloader into `IC704` (`0x000000..0x0EFFFF`).
   * *(Note: Do not supply `NO_BACKUP.TXT`—let `open705` stop safely before touching `IC901` since `IC901` already runs `1.20-E00`.)*
2. **Swap to E-Keyed `open705` Bootloader via `recovery.dat`:**
   * Copy the E-keyed `open705` bootloader/update image (`OPEN705_<ver>_UPD.dat`) to the SD card root as `recovery.dat` and select **Bootloader Menu Item 2** (`fwm.c` checks CRC/SHA-256 only—**no model key and no region check**).
   * After reboot, the bootloader's compiled-in `icom_id` is now **`JEBA88IP1BQAY3AV` (`-E00`)**.
3. **Run `Restore ICOM` with Unmodified `705E140.dat` or `705E141.dat`:**
   * Place a 100% unmodified official **`705E141.dat`** (or `705E140.dat`) on the SD card root as **`recovery.dat`** and select **Bootloader Menu Item 3 ("Restore ICOM")**.
   * `icom.c` verifies `JEBA88IP1BQAY3AV` matches the E-keyed bootloader and writes the unmodified Export image directly into `IC704` (`0x000000..0x9BFFFF`), completely removing `open705`.
4. **Result:**
   * Both `IC701` (Main CPU, with `JEBA88IP1BQAY3AV` at `0x20005040`) and `IC901` (Sub-CPU `1.20-E00`) are now **100% genuine Export IC-705**.
   * The radio accepts unmodified `705E141.dat`, future Icom `E` updates, and BI1BIF `E140` releases directly via **MENU -> SET -> SD Card -> Firmware Update** with zero patching.

---

## 6. Sub-CPU (`IC901`) vs. Hardware Gate (`SN74LVC2G08`) Timing & Power-Rail Notes

### 1. Simultaneous Assertion (`TXS` and `VTXS`/`UTXS`)
* **Sub-CPU Behavior (`sub/subfw/diag.c` & `docs/TX_OWN.md`):**
  * `IC901` (`STM32L051`) updates `PC6` (`TXS`), `PC7` (`VTXS`), and `PC8` (`UTXS`) atomically via `GPIOC->BSRR`—there is **no staggered firmware delay** between `TXS` and `VTXS`/`UTXS`.
  * During key-up, the Main CPU (`IC701`) latches all shift registers (`PASTB`, `RFSTB`) and DACs (`DMSTB`, `DPSTB`) **first**, and asserts `SCTXS` (`P4_9`) **last**. `IC901` only asserts `TXS`/`VTXS`/`UTXS` after `SCTXS` rises.
* **Shift-Register Glitch Immunity (`IC601`, `MC74HC4094`):**
  * `IC601` uses an internal storage latch updated on the rising edge of `PASTB` (pin 1 `STR`), so `VUF2S` (pin 5) and `VUF3S` (pin 6) do **not** ripple while serial bits are shifting in on `MDAT`/`MCK`.
  * Because `SN74LVC2G08` ANDs `VUF2S`/`VUF3S` with `TXS` (which stays `0 V` during all RX band changes and tuning), band switching in RX produces **zero glitch** on `VTXS` or `UTXS`.

### 2. Power-Rail Sequencing & Pulldown Requirement (`3R3V` vs. `H3R3V`)
* **Rail Alignment:** `IC901` runs on the always-on `H3R3V` rail, whereas `IC601` (`MC74HC4094`) runs on the switched `3R3V` (`PWRS`) rail. Powering the `SN74LVC2G08` from **`3R3V`** keeps it synchronized with `IC601` and uses `SN74LVC`'s `Ioff` partial-power-down isolation when `3R3V` is off.
* **Downstream `100 kΩ` Pulldowns Required:** If `EP56` (`VTXS`) and `EP54` (`UTXS`) are lifted on `MAIN UNIT`, `IC901`'s internal pulldowns remain on the isolated `IC901` side. Add a **`100 kΩ` pulldown resistor to `GND`** on both `SN74LVC2G08` outputs (`Y1 -> VTXS` and `Y2 -> UTXS`) so the gates never float during power-on/off transitions.
