# Seeeduino XIAO `MC74HC4094` Shift-Register Logic Sniffer (`ic705_shift_sniffer.ino`)

This Arduino sketch turns a 3.3 V **Seeeduino XIAO** (SAMD21 or RP2040) into a dedicated protocol decoder for the IC-705's `MC74HC4094ADTR2G` serial-to-parallel shift registers (`IC152–IC156` on `RF UNIT` and `IC601–IC603` on `PA-A UNIT`) plus the `VTXS` and `UTXS` transmit control lines.

## 1. Wiring (`MAIN UNIT` Top Side, `H115–H130, V12–V18` Above `J51`)

All tapped signals are **3.3 V CMOS** and are accessible directly on the top side of the `MAIN UNIT` under the first 6-screw shield cover:

| Seeeduino XIAO Pin | IC-705 `MAIN UNIT` Test Point | Signal Name | Function |
| :--- | :--- | :--- | :--- |
| **`GND`** | Chassis metal shield frame | `GND` | Common ground (connect first) |
| **`D0`** | **`EP62`** (`J51` pin 35) | `MCK` | Shift-register clock (rising edge) |
| **`D1`** | **`EP60`** (`J51` pin 37) | `MDAT` | Serial data (`MSB` first) |
| **`D2`** | **`EP59`** (`J51` pin 39) | `RFSTB` | `RF UNIT` 40-bit latch (`IC152–IC156`) |
| **`D3`** | **`EP64`** (`J51` pin 25) | `PASTB` | `PA-A UNIT` 24-bit latch (`IC601–IC603`) |
| **`D4`** | **`EP56`** (`J51` pin 21) | `VTXS` | VHF TX enable (`0` = off, `1` = +3.3 V) |
| **`D5`** | **`EP54`** (`J51` pin 19) | `UTXS` | UHF TX enable (`0` = off, `1` = +3.3 V) |

## 2. Bench Capture Procedure
1. Flash `ic705_shift_sniffer.ino` onto your Seeeduino XIAO (`Seeeduino XIAO` or `Seeed XIAO RP2040` in Arduino IDE) and open the Serial Monitor at **115200 baud**.
2. Connect `GND` first, then attach `D0–D5` using fine kynar / wire-wrap leads tacked onto the ferrite bead end caps (`EP62`, `EP60`, `EP59`, `EP64`, `EP56`, `EP54`).
3. With the IC-705 connected to a dummy load (at `0%` RF power), key PTT at **`145.500 MHz`** (valid TX baseline) and compare the decoded `[RFSTB]` and `[PASTB]` active signal lists against **`146.500 MHz`** (inhibited TX).
