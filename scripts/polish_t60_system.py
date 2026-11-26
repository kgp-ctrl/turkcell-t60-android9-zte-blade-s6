#!/usr/bin/env python3
"""Polish an Android 9 ext4 system.img for Turkcell T60 (P839T60).

Run as root on Linux/WSL:
  1. Compiles hal/sensors/t60_sensors_wrapper.c -> /vendor/lib/hw/sensors.msm8916.so
     (preserving original Cywee HAL as sensors.msm8916.orig.so -> 30/30 hardware sensors)
  2. Links /system/etc/acdbdata -> /vendor/etc/acdbdata
  3. Sets ro.product.model=Turkcell T60 (preserving Play Store certified fingerprint)
  4. Removes obsolete Blade S6 recovery-from-boot.p / install-recovery.sh
  5. Installs patched OV5648-5Mp-FF front camera driver + 6 chromatix libraries
  6. Installs Turkcell T60 signed Venus video codec firmware (/vendor/firmware/venus.*)
  7. Applies +22 dB internal dual-mic gain boost to /vendor/etc/mixer_paths_mtp.xml
  8. Sets exact NUL-terminated SELinux security.selinux extended attributes and runs e2fsck -fy
"""
import argparse
import os
import shutil
import subprocess


def main():
    ap = argparse.ArgumentParser(description="Polish Android 9 system.img for Turkcell T60 (P839T60)")
    ap.add_argument("--system-img", required=True, help="Input/output ext4 system.img (modified in-place)")
    ap.add_argument("--gcc-prefix", required=True, help="ARM32 GCC toolchain prefix (e.g. /opt/arm-eabi-4.8/bin/arm-eabi-)")
    ap.add_argument("--wrapper-src", default="./hal/sensors/t60_sensors_wrapper.c", help="Path to t60_sensors_wrapper.c")
    ap.add_argument("--ov5648-dir", required=True, help="Directory with patched libmmcamera_ov5648_q5v22e_t60.so + 6 chromatix .so files")
    ap.add_argument("--venus-dir", required=True, help="Directory with Turkcell T60 signed venus.b00..b04, venus.mbn, venus.mdt")
    ap.add_argument("--out-copy", default=None, help="Optional destination path to copy the finished image")
    args = ap.parse_args()

    mnt = "/tmp/t60_sys_polish"
    wrapper_so = "/tmp/sensors.msm8916.t60.so"
    os.makedirs(mnt, exist_ok=True)

    subprocess.run(["mount", "-o", "rw,loop", args.system_img, mnt], check=True)
    try:
        print("=== 1. Compiling t60_sensors_wrapper.c ===")
        subprocess.run([
            args.gcc_prefix + "gcc", "-std=gnu99", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra",
            "-march=armv7-a", "-mfpu=vfpv3-d16", "-mfloat-abi=softfp",
            "-nostdlib", "-Wl,-soname,sensors.msm8916.so", "-Wl,--no-undefined",
            args.wrapper_src,
            f"{mnt}/lib/libc.so", f"{mnt}/lib/libdl.so", f"{mnt}/lib/liblog.so",
            "-lgcc", "-o", wrapper_so
        ], check=True)
        subprocess.run([args.gcc_prefix + "strip", "--strip-unneeded", wrapper_so], check=True)

        print("=== 2. Installing T-Sensor HAL wrapper ===")
        hw_dir = f"{mnt}/vendor/lib/hw"
        orig_so = f"{hw_dir}/sensors.msm8916.orig.so"
        cur_so = f"{hw_dir}/sensors.msm8916.so"
        if not os.path.exists(orig_so):
            shutil.move(cur_so, orig_so)
        shutil.copyfile(wrapper_so, cur_so)
        for p in (cur_so, orig_so):
            os.chmod(p, 0o644)
            os.chown(p, 0, 0)
            os.setxattr(p, "security.selinux", b"u:object_r:vendor_file:s0\x00")

        print("=== 3. Linking /etc/acdbdata -> /vendor/etc/acdbdata ===")
        acdb_link = f"{mnt}/etc/acdbdata"
        if os.path.islink(acdb_link) or os.path.exists(acdb_link):
            os.unlink(acdb_link)
        os.symlink("/vendor/etc/acdbdata", acdb_link)
        os.setxattr(acdb_link, "security.selinux", b"u:object_r:system_file:s0\x00", follow_symlinks=False)

        print("=== 4. Setting ro.product.model=Turkcell T60 (fingerprint preserved) ===")
        for prop_path in [f"{mnt}/build.prop", f"{mnt}/vendor/build.prop"]:
            if not os.path.isfile(prop_path):
                continue
            txt = open(prop_path, "r").read()
            txt2 = txt.replace("ro.product.model=Blade S6", "ro.product.model=Turkcell T60")
            txt2 = txt2.replace("ro.product.vendor.model=Blade S6", "ro.product.vendor.model=Turkcell T60")
            if txt2 != txt:
                open(prop_path, "w").write(txt2)

        print("=== 5. Removing obsolete Blade S6 recovery auto-patcher ===")
        for dead in [f"{mnt}/recovery-from-boot.p", f"{mnt}/bin/install-recovery.sh"]:
            if os.path.exists(dead):
                os.remove(dead)

        print("=== 6. Installing OV5648-5Mp-FF front camera driver & chromatix libraries ===")
        ov_files = [
            ("libmmcamera_ov5648_q5v22e_t60.so", "libmmcamera_ov5648_q5v22e.so"),
            ("libchromatix_ov5648_q5v22e_common.so", "libchromatix_ov5648_q5v22e_common.so"),
            ("libchromatix_ov5648_q5v22e_preview.so", "libchromatix_ov5648_q5v22e_preview.so"),
            ("libchromatix_ov5648_q5v22e_snapshot.so", "libchromatix_ov5648_q5v22e_snapshot.so"),
            ("libchromatix_ov5648_q5v22e_default_video.so", "libchromatix_ov5648_q5v22e_default_video.so"),
            ("libchromatix_ov5648_q5v22e_default_video_hd.so", "libchromatix_ov5648_q5v22e_default_video_hd.so"),
            ("libchromatix_ov5648_q5v22e_zsl.so", "libchromatix_ov5648_q5v22e_zsl.so"),
        ]
        vlib = f"{mnt}/vendor/lib"
        for src_name, dst_name in ov_files:
            dst_p = os.path.join(vlib, dst_name)
            shutil.copyfile(os.path.join(args.ov5648_dir, src_name), dst_p)
            os.chmod(dst_p, 0o644)
            os.chown(dst_p, 0, 0)
            os.setxattr(dst_p, "security.selinux", b"u:object_r:vendor_file:s0\x00")

        print("=== 7. Installing Turkcell T60 signed Venus video firmware ===")
        vfw = f"{mnt}/vendor/firmware"
        for fn in ["venus.b00", "venus.b01", "venus.b02", "venus.b03", "venus.b04", "venus.mbn", "venus.mdt"]:
            dst_p = os.path.join(vfw, fn)
            shutil.copyfile(os.path.join(args.venus_dir, fn), dst_p)
            os.chmod(dst_p, 0o644)
            os.chown(dst_p, 0, 0)
            os.setxattr(dst_p, "security.selinux", b"u:object_r:firmware_file:s0\x00")

        print("=== 8. Patching mixer_paths_mtp.xml (+22 dB internal mic capture boost) ===")
        mixer_p = f"{mnt}/vendor/etc/mixer_paths_mtp.xml"
        mic_patcher = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "patches", "audio", "patch_mixer_mic_gain.py")
        subprocess.run(["python3", mic_patcher, "--src", mixer_p, "--dst", mixer_p, "--adc-gain", "8", "--dec-gain", "100"], check=True)
        os.chmod(mixer_p, 0o644)
        os.chown(mixer_p, 0, 0)
        os.setxattr(mixer_p, "security.selinux", b"u:object_r:vendor_configs_file:s0\x00")

        subprocess.run(["sync"], check=True)
    finally:
        subprocess.run(["umount", mnt], check=True)

    print("=== 9. Running e2fsck -fy ===")
    r = subprocess.run(["e2fsck", "-fy", args.system_img], capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip())
    assert r.returncode in (0, 1), f"e2fsck failed with code {r.returncode}"

    if args.out_copy:
        shutil.copyfile(args.system_img, args.out_copy)
        print(f"Copied final image to {args.out_copy} ({os.path.getsize(args.out_copy)} bytes)")


if __name__ == "__main__":
    main()
