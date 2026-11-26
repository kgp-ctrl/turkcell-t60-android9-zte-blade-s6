# Turkcell T60 (ZTE P839T60) — Android 9 Port

Hardware port of `/e/OS 0.23-p` (Android 9, originally built for the ZTE Blade S6 / `p839f30`) to the Turkcell T60 (`ZTE P839T60`, Snapdragon 615 / MSM8939), with OpenGApps ARM 9.0 Pico included.

The T60 shares the same SoC and most of the board with the Blade S6, but differs in display panel, touchscreen, LED controller, front camera, video firmware signature, and sensor hub. This repo contains the kernel patches, device tree builder, sensor HAL wrapper, camera/audio patches, and EDL flashing script needed to run the Blade S6 build on T60 hardware.

## Status

Working:
- Boot, display, sleep/wake, touchscreen, capacitive buttons, home LED
- Wi-Fi, Bluetooth, cellular/modem, GPS
- Rear camera (13 MP + flash) and front camera (5 MP)
- Hardware video recording and playback (1080p rear, 720p front)
- Speaker, earpiece, microphones
- Sensors (motion sensors plus barometer, ambient temperature, and humidity)
- Google Play Store

Notes:
- SELinux is permissive (inherited from the Blade S6 base boot image).
- 32-bit ARM (`armeabi-v7a`) userland, matching the stock T60 vendor blobs.
- Android 9 no longer receives official security patches.

## Install

Prebuilt images (`boot`, `recovery`, `system`, firehose loader, and `qdl.exe`) are under **Releases**.

1. Download this repository and extract it.
2. Download the release package from **Releases** and extract `images/` and `tools/` into the same folder.
3. Run `install.bat` on Windows and pick option `1` to back up your stock partitions (`modemst1`, `modemst2`, `fsg`, `persist`, `boot`, `recovery`), check SHA-256 hashes, and flash via Qualcomm EDL (9008).
4. If coming from stock Android 5.0.2, boot recovery (`Vol+` + `Power`) and do a factory reset before first boot.

Your microSD card is not touched. See [INSTALL.md](INSTALL.md) for driver setup, EDL instructions, Linux/macOS flashing commands, and restoring stock.

## Repository layout

- `install.bat` — Windows EDL backup and flash script
- `INSTALL.md` — flashing instructions and stock restore
- `BUILDING.md` — rebuilding the kernel, DTB, and system image from source
- `SHA256SUMS.txt` — SHA-256 checksums for the release images
- `hal/sensors/t60_sensors_wrapper.c` — sensor HAL wrapper exposing T60 environment sensors
- `patches/kernel/` — Goodix GT9xx, LM3642 flash, OTM1284A panel, and Cywee sensor hub kernel patches
- `patches/dtb/build_full_t60_dtb.py` — T60 QCDT v3 device tree builder
- `patches/camera/patch_ov5648_t60.py` — adapts the MSM8939 OV5648 front camera module for T60
- `patches/audio/patch_mixer_mic_gain.py` — adjusts `mixer_paths_mtp.xml` mic capture gain
- `scripts/` — `boot`/`recovery` packer and `system.img` patcher

## Upstream / credits

- Base ROM: `/e/OS 0.23-p` for ZTE Blade S6 (`p839f30`)
- Kernel base: `Lightwars/android_kernel_zte_msm8939` (Linux 3.10.108)
- GApps: OpenGApps ARM 9.0 Pico
- T60 Venus firmware: `IsikUgurlu/android_vendor_zte_p839t60`
- Base OV5648 module: `TheMuppets/proprietary_vendor_alcatel` (`idol3`)
- Flashing tool: Linaro `qdl`
