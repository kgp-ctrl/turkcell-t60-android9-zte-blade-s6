#!/usr/bin/env python3
"""Adapt MSM8939 libmmcamera_ov5648_q5v22e.so (18,900 B) for Turkcell T60 (P839T60).

Turkcell T60 ships an OmniVision OV5648-5Mp-FF (fixed-focus 5 MP) front camera on
qcom,camera@1 / CSIPHY1 with GPIO-controlled VANA (GPIO 69), VDIG (GPIO 17),
RESET (GPIO 28), STANDBY (GPIO 33), MCLK1 (GPIO 27), and VREG L6 (CAM_VIO).

Applied surgical ELF modifications:
  1. camera_id: 0 -> 1 (bind to qcom,camera@1 front camera slot)
  2. power_setting_array: 11 Idol3 rear entries -> 9 Turkcell T60 front GPIO entries
  3. is_flash_supported: 1 -> 0 (no front LED flash)
  4. sensor_init_params: (modes=0, position=1 FRONT, mount_angle=90 matching T60 DTB)
  5. csi_lane_params.csi_phy_sel: 0 -> 1 (front CSIPHY1)
  6. actuator_name & eeprom_name -> NULL (fixed focus, no EEPROM) + clean .rel.dyn
     compaction updating DT_RELSZ (640 -> 624), DT_RELCOUNT (79 -> 77), and sh_size.
"""
import argparse
import os
import struct
import subprocess


def main():
    ap = argparse.ArgumentParser(description="Patch MSM8939 libmmcamera_ov5648_q5v22e.so for Turkcell T60")
    ap.add_argument("--src", required=True, help="Source MSM8939 libmmcamera_ov5648_q5v22e.so (18900 B)")
    ap.add_argument("--out", required=True, help="Output patched .so path")
    args = ap.parse_args()

    raw = bytearray(open(args.src, "rb").read())
    assert len(raw) == 18900, f"Unexpected source size: {len(raw)} (expected 18900)"

    assert struct.unpack_from("<I", raw, 0x3230)[0] == 0, "Expected original camera_id == 0"
    assert struct.unpack_from("<H", raw, 0x3234)[0] == 0x6c, "Expected slave_addr == 0x6c"
    assert struct.unpack_from("<I", raw, 0x3240)[0] == 0x5648300a, "Expected OV5648 ID 0x5648 @ 0x300a"
    assert struct.unpack_from("<IH", raw, 0x34e4) == (0x48c0, 11), "Expected power_up @0x48c0 cnt=11"
    assert struct.unpack_from("<I", raw, 0x37a4)[0] == 1, "Expected original is_flash_supported == 1"
    assert struct.unpack_from("<3I", raw, 0x38b4) == (0, 0, 90), "Expected original init_params (0,0,90)"
    assert raw[0x3f34:0x3f3c] == bytes.fromhex("2043070100000000"), "Expected original csi_lane_params"
    assert struct.unpack_from("<2I", raw, 0x3d48) == (0x24d6, 0x24dc), "Expected original actuator/eeprom ptrs"

    # 1. camera_id: 0 -> 1
    struct.pack_into("<I", raw, 0x3230, 1)

    # 2. 9-entry Turkcell T60 qcom,camera@1 power-up sequence
    struct.pack_into("<H", raw, 0x34e8, 9)
    raw[0x38c0 : 0x38c0 + 11 * 56] = b"\x00" * (11 * 56)
    t60_power_up = [
        (2, 1, 0,        5),   # SENSOR_VREG  CAM_VIO (L6 1.8V)
        (1, 4, 2,        5),   # SENSOR_GPIO  GPIO_VANA (GPIO 69 HIGH)
        (1, 5, 2,        1),   # SENSOR_GPIO  GPIO_VDIG (GPIO 17 HIGH)
        (1, 0, 0,        2),   # SENSOR_GPIO  GPIO_RESET (GPIO 28 LOW)
        (1, 0, 2,       10),   # SENSOR_GPIO  GPIO_RESET (GPIO 28 HIGH)
        (1, 1, 0,        2),   # SENSOR_GPIO  GPIO_STANDBY (GPIO 33 LOW)
        (1, 1, 2,        5),   # SENSOR_GPIO  GPIO_STANDBY (GPIO 33 HIGH)
        (0, 0, 24000000, 10),  # SENSOR_CLK   SENSOR_CAM_MCLK 24 MHz
        (3, 0, 0,        0),   # SENSOR_I2C_MUX
    ]
    for idx, (st, sv, cv, dl) in enumerate(t60_power_up):
        struct.pack_into("<IH2xIH", raw, 0x38c0 + idx * 56, st, sv, cv, dl)

    # 3. No front flash
    struct.pack_into("<I", raw, 0x37a4, 0)

    # 4. Facing Front (1), upright mount_angle 90 deg (matching stock T60 DTB 0x5a)
    struct.pack_into("<3I", raw, 0x38b4, 0, 1, 90)

    # 5. Front MIPI CSI PHY1
    raw[0x3f3a] = 1

    # 6. Null out actuator_name & eeprom_name + compact .rel.dyn
    struct.pack_into("<2I", raw, 0x3d48, 0, 0)
    rel_off, rel_cnt = 0x4a4, 80
    entries = [struct.unpack_from("<II", raw, rel_off + i * 8) for i in range(rel_cnt)]
    kept = [(ro, ri) for (ro, ri) in entries if ro not in (0x4d48, 0x4d4c)]
    assert len(kept) == 78 and all(ri == 0x17 for (_, ri) in kept[:77])
    raw[rel_off : rel_off + rel_cnt * 8] = b"\x00" * (rel_cnt * 8)
    for i, (ro, ri) in enumerate(kept):
        struct.pack_into("<II", raw, rel_off + i * 8, ro, ri)

    dyn_off, dyn_sz = 0x2ea8, 0x110
    patched_relsz = patched_relcnt = False
    for off in range(dyn_off, dyn_off + dyn_sz, 8):
        tag, val = struct.unpack_from("<II", raw, off)
        if tag == 0x12:
            assert val == 640
            struct.pack_into("<I", raw, off + 4, 624)
            patched_relsz = True
        elif tag == 0x6ffffffa:
            assert val == 79
            struct.pack_into("<I", raw, off + 4, 77)
            patched_relcnt = True
    assert patched_relsz and patched_relcnt

    e_shoff = struct.unpack_from("<I", raw, 32)[0]
    e_shentsize, e_shnum = struct.unpack_from("<HH", raw, 46)
    patched_sh = False
    for i in range(e_shnum):
        sh_off = e_shoff + i * e_shentsize
        sh_type, _, _, sh_offset, sh_size = struct.unpack_from("<5I", raw, sh_off + 4)
        if sh_type == 9 and sh_offset == rel_off and sh_size == 640:
            struct.pack_into("<I", raw, sh_off + 20, 624)
            patched_sh = True
    assert patched_sh

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    open(args.out, "wb").write(raw)
    print(f"Patched {args.out} ({len(raw)} bytes) cleanly.")

    # Optional readelf check if available
    try:
        r_out = subprocess.check_output(["readelf", "-r", args.out], text=True)
        assert "00004d48" not in r_out and "00004d4c" not in r_out
        print("readelf relocation verification passed.")
    except FileNotFoundError:
        pass


if __name__ == "__main__":
    main()
