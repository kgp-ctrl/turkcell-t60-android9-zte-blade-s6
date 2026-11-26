# Building From Source

Steps to reproduce `boot_t60_android9.img`, `recovery_t60_android9.img`, and `system_t60_android9_gapps.img` on Linux or WSL2 (Ubuntu/Debian).

## Upstream inputs

1. **Kernel source:** `Lightwars/android_kernel_zte_msm8939` (Linux 3.10.108 with Pie binder backports)
2. **Toolchain:** Android prebuilt GCC 4.8 `arm-eabi-`
3. **Base ROM:** `e-0.23-p-20240129-UNOFFICIAL-p839f30.zip` (`/e/OS` for ZTE Blade S6; unpack `system.new.dat.br` with `brotli` + `sdat2img` to a 2 GiB ext4 `system.img`)
4. **Stock T60 `boot.img`:** extracted from stock Android 5.0.2 (source for the stock device tree)
5. **GApps (optional):** `open_gapps-arm-9.0-pico-*.zip`
6. **Proprietary blobs (not stored in this repo):**
   - `TheMuppets/proprietary_vendor_alcatel` (`cm-13.0`, `idol3`): `libmmcamera_ov5648_q5v22e.so` (`18,900 B`) and the 6 `libchromatix_ov5648_q5v22e_*.so` files
   - `IsikUgurlu/android_vendor_zte_p839t60` (`lineage-16.0`, `proprietary/vendor/firmware/`): `venus.b00`–`venus.b04`, `venus.mbn`, `venus.mdt`

## Build steps

### 1. Patch and build the kernel

```bash
export KERNEL_DIR=/path/to/android_kernel_zte_msm8939
export ARCH=arm
export CROSS_COMPILE=/path/to/arm-eabi-4.8/bin/arm-eabi-

python3 patches/kernel/patch_gt9xx.py --kernel-dir "$KERNEL_DIR"   # patches gt9xx.c + touchscreen/Makefile
python3 patches/kernel/patch_flash_uaf.py --kernel-dir "$KERNEL_DIR"
python3 patches/kernel/patch_panel_ce.py --kernel-dir "$KERNEL_DIR"
python3 patches/kernel/patch_cwmcu_t60_env.py --kernel-dir "$KERNEL_DIR"

make -C "$KERNEL_DIR" O=./out HOSTCFLAGS="-fcommon" p839f30_defconfig

# Apply these overrides in ./out/.config, then run olddefconfig:
#   CONFIG_TOUCHSCREEN_GT9XX=y
#   CONFIG_GT9XX_TOUCHPANEL_DRIVER=y
#   # CONFIG_GT9XX_TOUCHPANEL_UPDATE is not set
#   # CONFIG_GT9XX_TOUCHPANEL_DEBUG is not set
#   # CONFIG_TOUCHSCREEN_SYNAPTICS_DSX_v21 is not set
#   # CONFIG_TP_WAKEUP_GESTURE is not set
#   CONFIG_ZTE_NOT_INCELL_LCD=y          # required for clean display wake
#   # CONFIG_ZTE_AKM_HIFI is not set     # T60 does not have the Blade S6 AKM DAC
#   CONFIG_ZRAM=y
#   CONFIG_ZRAM_LZ4_COMPRESS=y
#   CONFIG_CRYPTO_LZ4=y
# HOSTCFLAGS="-fcommon" is needed for dtc on GCC 10+ hosts.
make -C "$KERNEL_DIR" O=./out HOSTCFLAGS="-fcommon" olddefconfig
make -C "$KERNEL_DIR" O=./out HOSTCFLAGS="-fcommon" -j$(nproc) zImage
```

### 2. Build the T60 device tree (QCDT v3)

```bash
python3 patches/dtb/build_full_t60_dtb.py \
  --stock-dt ./work/stock_t60_boot.img \
  --base-boot ./work/eos_boot.img \
  --out ./work/t60_full_qcdt.img
```

### 3. Pack `boot` and `recovery`

```bash
python3 scripts/pack_t60_android9.py \
  --zimage ./out/arch/arm/boot/zImage \
  --qcdt ./work/t60_full_qcdt.img \
  --rom-zip ./work/e-0.23-p-20240129-UNOFFICIAL-p839f30.zip \
  --out-dir ./images
```

### 4. Patch the OV5648 front camera module

```bash
python3 patches/camera/patch_ov5648_t60.py \
  --src ./work/ov5648_blobs/libmmcamera_ov5648_q5v22e.so \
  --out ./work/ov5648_blobs/libmmcamera_ov5648_q5v22e_t60.so
```

### 5. Patch `system.img`

Run as root on Linux/WSL. This compiles the sensor HAL wrapper, installs the OV5648 module and chromatix libs, installs T60 Venus firmware, applies `patches/audio/patch_mixer_mic_gain.py` (`ADC=8`, `DEC=100`), sets NUL-terminated `security.selinux` xattrs, and runs `e2fsck -fy`:

```bash
sudo python3 scripts/polish_t60_system.py \
  --system-img ./work/system_gapps.img \
  --gcc-prefix /path/to/arm-eabi-4.8/bin/arm-eabi- \
  --wrapper-src ./hal/sensors/t60_sensors_wrapper.c \
  --ov5648-dir ./work/ov5648_blobs \
  --venus-dir ./work/t60_venus_fw \
  --out-copy ./images/system_t60_android9_gapps.img
```
