r"""Patch any BI1BIF J140 release ZIP (or J140 .dat) for Australian (VK) / US band limits.

Creates two ready-to-use folders inside <output_dir>:
  1. STEP1_STOCK_705J140\IC-705\705J140.dat         (Flash this first to preserve AB17 dual-boot)
  2. STEP2_BI1BIF_VK\IC-705\705J140_BI1BIF_VK.dat  (Flash second, along with .BIN, APP, and LANG)

Usage:
    py patch_bi1bif_j140_to_vk.py <bi1bif_j140.zip | patched_j140.dat> <stock_705J140.dat> <output_dir>
"""

from hashlib import sha256
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import zipfile

BASE_DIR = Path(__file__).resolve().parent
TOOLS_DIR = BASE_DIR / "tools"
sys.path[:0] = [str(BASE_DIR), str(TOOLS_DIR)]

from tools.decode_705_main import decode_main
from tools.firmware_scan import layout
from tools.splice_repack import rebuild

B = 0x20005000
MAX_J140_MAIN_BYTES = 4194304

# Region 1 (US/VK) selector stub (44 bytes at 0x200984a0)
C1_H0 = bytes.fromhex(
    "0100a0e31eff2fe10000a0e31eff2fe1"
    "000057e30500d6051eff2f0110402de9"
    "000096e57ca901eb34a901eb0040a0e1"
    "010000ea0100a0e31eff2fe1"
)

def u32(buf: bytes, addr: int) -> int:
    return struct.unpack_from("<I", buf, addr - B)[0]

def find_wideband_tx_table(buf: bytes) -> int:
    """Locate the start address of BI1BIF's built-in 144-148 MHz / 420-450 MHz TX table."""
    needle = struct.pack("<II", 144000000, 148000000)
    idx = buf.find(needle, 0x20300000 - B, 0x20310000 - B)
    if idx == -1:
        raise ValueError("Could not locate 144-148 MHz TX table in J140 image")
    # Walk backward in 8-byte (low, high) pairs until we hit the 0xFFFFFFFF sentinel of the previous table
    pos = idx
    while pos >= 8 and struct.unpack_from("<I", buf, pos - 4)[0] != 0xFFFFFFFF:
        pos -= 8
    start_addr = B + pos
    assert u32(buf, start_addr) == 1800000, f"Unexpected table start value at {hex(start_addr)}"
    return start_addr

def patch_j140_main_to_vk(j140_dat: bytes) -> bytes:
    """Point Region 1 (US/VK) to BI1BIF's built-in 148/450 MHz TX table without overwriting adjacent tables."""
    info = layout(j140_dat)
    if not info["all_records_valid"] or info["trailer_hex"] != "4075":
        raise ValueError("Input J140 .dat failed envelope verification")

    _, main_raw, _ = decode_main(j140_dat)
    if len(main_raw) > MAX_J140_MAIN_BYTES:
        raise ValueError(
            f"Main CPU image ({len(main_raw):,} bytes) exceeds maximum limit ({MAX_J140_MAIN_BYTES:,} bytes)."
        )

    m = bytearray(main_raw)

    # 1. Verify expected J140 ROM anchors and locate the built-in wideband TX table
    assert u32(m, 0x20098CCC) == 0xE59F1540, "Unexpected instruction at 0x20098ccc"
    assert u32(m, 0x20300830) == 0x20300780, "Unexpected RX0 table pointer at 0x20300830"
    wb_tx_addr = find_wideband_tx_table(m)

    # 2. Switch primary region selector to Region 1 (US/VK 25 kHz VHF steps & repeater offsets)
    m[0x200984A0 - B : 0x200984A0 - B + len(C1_H0)] = C1_H0
    struct.pack_into("<I", m, 0x20300844 + 4 - B, wb_tx_addr)
    struct.pack_into("<I", m, 0x20099214 - B, wb_tx_addr)
    struct.pack_into("<I", m, 0x20098CCC - B, 0xE3A01000)

    # 3. Expand secondary hardware band-edge limits from 146/440 MHz to 148/450 MHz
    assert u32(m, 0x2030079C) == 146000000 and u32(m, 0x203007A4) == 440000000, "Unexpected 146/440 MHz table entries"
    struct.pack_into("<I", m, 0x2030079C - B, 148000000)
    struct.pack_into("<I", m, 0x203007A4 - B, 450000000)

    assert u32(m, 0x200988AC) == 0xE35C0003, 'Unexpected instruction at 0x200988ac'
    struct.pack_into('<I', m, 0x200988AC - B, 0xEA000028)

    print(f"Repacking patched Main CPU (Region 1 TX -> {hex(wb_tx_addr)}) into J140 envelope...")
    rebuilt = rebuild(j140_dat, bytes(m))

    v_info = layout(rebuilt)
    if not v_info["all_md5_match"] or not v_info["all_records_valid"]:
        raise RuntimeError("Rebuilt .dat failed MD5 envelope verification")

    return rebuilt

def main():
    if len(sys.argv) != 4:
        print("Usage: py patch_bi1bif_j140_to_vk.py <bi1bif_j140.zip|j140.dat> <stock_705J140.dat> <output_dir>")
        sys.exit(1)

    in_path = Path(sys.argv[1]).resolve()
    stock_j140_path = Path(sys.argv[2]).resolve()
    out_dir = Path(sys.argv[3]).resolve()

    stock_bytes = stock_j140_path.read_bytes()
    if b"-J00" not in stock_bytes[:64]:
        raise ValueError(f"{stock_j140_path.name} is not a stock Japanese (-J00) 705J140.dat file")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        if in_path.suffix.lower() == ".zip":
            with zipfile.ZipFile(in_path, "r") as zf:
                zf.extractall(tmp_dir)
            dat_files = list(tmp_dir.rglob("*.dat"))
            if len(dat_files) != 1:
                raise ValueError(f"Expected 1 .dat file inside {in_path.name}, found {len(dat_files)}")
            bi1bif_dat_path = dat_files[0]
            ic705_src = bi1bif_dat_path.parent
        else:
            bi1bif_dat_path = in_path
            ic705_src = None

        bi1bif_bytes = bi1bif_dat_path.read_bytes()
        if b"-J00" not in bi1bif_bytes[:64]:
            raise ValueError(
                f"{bi1bif_dat_path.name} is not a J140 (-J00) build. "
                "Please convert stock 705J140.dat (Japanese version) on BI1BIF's website."
            )

        print(f"Patching {bi1bif_dat_path.name} for Australian (VK) / US band limits...")
        patched_vk_bytes = patch_j140_main_to_vk(bi1bif_bytes)

        # Folder 1: Stock 705J140.dat (to install first for AB17 dual-boot slot preservation)
        step1_dir = out_dir / "STEP1_STOCK_705J140" / "IC-705"
        step1_dir.mkdir(parents=True, exist_ok=True)
        (step1_dir / "705J140.dat").write_bytes(stock_bytes)

        # Folder 2: Patched BI1BIF VK firmware + companion .BIN / APP / LANG files
        step2_dir = out_dir / "STEP2_BI1BIF_VK" / "IC-705"
        step2_dir.mkdir(parents=True, exist_ok=True)

        if ic705_src is not None:
            for item in ic705_src.iterdir():
                if item.suffix.lower() == ".dat":
                    continue
                dest = step2_dir / item.name
                if item.is_dir():
                    shutil.copytree(item, dest, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest)

        out_dat_name = "705J140_BI1BIF_VK.dat"
        (step2_dir / out_dat_name).write_bytes(patched_vk_bytes)

        print("\nSUCCESS! Created two staged SD-card folders:")
        print(f"  1. Flash FIRST  (Stock AB17 slot) : {step1_dir}\\705J140.dat")
        print(f"  2. Flash SECOND (BI1BIF VK build) : {step2_dir}\\{out_dat_name}")
        print(f"     SHA-256: {sha256(patched_vk_bytes).hexdigest()[:16]}...")
        if ic705_src is not None:
            print("     Companion .BIN, APP, and LANG folders copied into STEP2_BI1BIF_VK\\IC-705.")

if __name__ == "__main__":
    main()




