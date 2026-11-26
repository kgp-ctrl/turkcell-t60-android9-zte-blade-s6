# Installation Guide

Flashing is done over Qualcomm EDL (9008) mode. No unlocked bootloader or pre-installed custom recovery is needed, and the external microSD card is not touched.

## Requirements

- Windows 10/11 PC (or Linux/macOS with Linaro `qdl`) and a data-capable Micro-USB cable
- Phone charged above 50%
- WinUSB driver for EDL mode on Windows:
  - In EDL mode the phone appears in Device Manager as `QHSUSB__BULK` or `Qualcomm HS-USB QDLoader 9008` (`VID_05C6&PID_9008`).
  - `qdl.exe` uses WinUSB (`libusb`). If `qdl.exe` does not see the device, open [Zadig](https://zadig.akeo.ie/) -> **Options -> List All Devices** -> select `QHSUSB__BULK` (`05C6:9008`) -> install **WinUSB**.
- Release files from **Releases** extracted into this repository folder:
  - `tools\qdl\qdl.exe`
  - `images\0090b0e100040000_9764995d53559360_fhprg_peek.bin`
  - `images\boot_t60_android9.img`
  - `images\recovery_t60_android9.img`
  - `images\system_t60_android9_gapps.img`

## Entering EDL (9008) mode

Hardware buttons (works even if the phone does not boot):
1. Power off the phone completely and unplug the USB cable.
2. Hold **Volume Up + Volume Down** together.
3. Plug the USB cable into the PC while holding both buttons.
4. Hold for 3 seconds and release. The screen stays black.

If the phone is already booted with USB debugging enabled and `adb.exe` is available, `install.bat` can also run `adb reboot edl`.

## Flashing on Windows

1. Run `install.bat`.
2. Pick **`[1] Backup + Verify + Flash`**.
3. The script backs up your unique IMEI/EFS and stock firmware partitions (`modemst1`, `modemst2`, `fsg`, `fsc`, `persist`, `devinfo`, `ztecfg`, `boot`, `recovery`, `misc`, `aboot`, `tz`, `rpm`, `sbl1`, `hyp`) into `stock_backup\`, verifies `SHA256SUMS.txt`, and flashes `boot`, `recovery`, and `system` (~95 seconds).

Keep `stock_backup\` safe. Those EFS partitions are unique to your phone.

## First boot

- **From stock Android 5.0.2:** Boot recovery once (hold **Volume Up + Power**), run **Factory reset**, then reboot. First boot takes 2–3 minutes.
- **Updating from an earlier build of this port:** No wipe needed.

## Manual flashing (Linux / macOS)

With [`qdl`](https://github.com/linux-msm/qdl) installed:

```bash
# 1. Back up EFS and stock boot/recovery first
mkdir -p stock_backup
qdl -s emmc images/0090b0e100040000_9764995d53559360_fhprg_peek.bin \
  read modemst1 stock_backup/modemst1.img \
  read modemst2 stock_backup/modemst2.img \
  read fsg stock_backup/fsg.img \
  read persist stock_backup/persist.img \
  read boot stock_backup/boot.img \
  read recovery stock_backup/recovery.img \
  read misc stock_backup/misc.img

# 2. Verify checksums
sha256sum -c SHA256SUMS.txt

# 3. Flash
qdl -s emmc images/0090b0e100040000_9764995d53559360_fhprg_peek.bin \
  write boot images/boot_t60_android9.img \
  write recovery images/recovery_t60_android9.img \
  write system images/system_t60_android9_gapps.img \
  write misc stock_backup/misc.img
```

## Restoring stock / recovery from bad flash

EDL (9008) lives in the SoC boot ROM, so flashing `boot`, `recovery`, or `system` cannot permanently brick the phone. Re-enter EDL (`Vol+` + `Vol-` + USB) and use `install.bat` -> **`[5] Restore stock boot & recovery`** (along with your stock Android 5.0.2 `system.img` if returning to stock).
