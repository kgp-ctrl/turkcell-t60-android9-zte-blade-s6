#!/usr/bin/env python3
"""Pack Turkcell T60 (P839T60) Android 9 boot.img and recovery.img.

Combines the compiled Linux 3.10.108 zImage, unified T60 QCDT image, and patched
/e/OS 0.23-p (LineageOS 16.0) ramdisks:
  - Enables 768 MiB LZ4 ZRAM swap (/fstab.zram, 4 streams, page-cluster=0, swappiness=60)
  - Sets USB product identity to "Turkcell T60"
  - Disables broken 64-bit /vendor/bin/time_daemon on 32-bit kernel
  - Keeps ro.adb.secure=1 (RELEASE-SECURE) by default
"""
import argparse
import gzip
import hashlib
import os
import re
import struct
import zipfile
import zlib


FSTAB_ZRAM = b'/dev/block/zram0 none swap defaults zramsize=805306368\n'


def pad2k(x):
    return x if len(x) % 2048 == 0 else x + b'\x00' * (2048 - len(x) % 2048)


def pack_img(src_bytes, zimage, qcdt, out_path, is_boot, debug_adb=False):
    k_sz, _, r_sz, _, _, _, _, pg, _, _ = struct.unpack('<10I', src_bytes[8:48])
    al = lambda x: ((x + pg - 1) // pg) * pg
    rdata = src_bytes[pg + al(k_sz) : pg + al(k_sz) + r_sz]
    cpio = gzip.decompress(rdata)
    pos = 0
    entries = []
    max_ino = 0
    while pos < len(cpio):
        assert cpio[pos:pos+6] == b'070701'
        hdr = cpio[pos:pos+110].decode('ascii')
        ino = int(hdr[6:14], 16); mode = int(hdr[14:22], 16)
        uid = int(hdr[22:30], 16); gid = int(hdr[30:38], 16)
        nlink = int(hdr[38:46], 16); mtime = int(hdr[46:54], 16)
        fsz = int(hdr[54:62], 16)
        dmaj = int(hdr[62:70], 16); dmin = int(hdr[70:78], 16)
        rmaj = int(hdr[78:86], 16); rmin = int(hdr[86:94], 16)
        nsz = int(hdr[94:102], 16)
        nm = cpio[pos+110 : pos+110+nsz-1].decode('utf-8')
        ds = (pos + 110 + nsz + 3) & ~3
        fd = cpio[ds : ds+fsz]
        pos = (ds + fsz + 3) & ~3
        if nm == 'TRAILER!!!':
            break
        if ino > max_ino:
            max_ino = ino

        if not is_boot and debug_adb:
            if nm == 'prop.default':
                txt = fd.decode('utf-8', 'ignore')
                txt = txt.replace('ro.secure=1', 'ro.secure=0').replace('ro.adb.secure=1', 'ro.adb.secure=0')
                txt += '\nservice.adb.root=1\nlineage.service.adb.root=1\n'
                fd = txt.encode('utf-8')
            if nm == 'init.rc':
                txt = fd.decode('utf-8', 'ignore')
                txt = txt.replace('start setup_adbd', 'write /dev/null 0')
                txt = txt.replace('class_start default', 'class_start default\n    setprop sys.usb.config adb')
                fd = txt.encode('utf-8')

        if is_boot and nm == 'init.qcom.rc':
            txt = fd.decode('utf-8', 'ignore')
            td_old = 'service time_daemon /vendor/bin/time_daemon\n   class late_start\n   user root\n   group root'
            td_new = 'service time_daemon /vendor/bin/time_daemon\n   class late_start\n   user root\n   group root\n   disabled'
            assert td_old in txt, 'time_daemon service block not found in init.qcom.rc!'
            txt = txt.replace(td_old, td_new, 1)
            txt += (
                '\n\n# Turkcell T60 (P839T60) optimizations\n'
                'on boot\n'
                '    write /sys/class/android_usb/android0/iProduct "Turkcell T60"\n'
                '    write /sys/block/zram0/comp_algorithm lz4\n'
                '    write /sys/block/zram0/max_comp_streams 4\n'
                '    write /proc/sys/vm/page-cluster 0\n'
                '    write /proc/sys/vm/swappiness 60\n'
                '    swapon_all /fstab.zram\n'
            )
            if debug_adb:
                txt += (
                    '\n# DEBUG ONLY: force ADB enabled\n'
                    'on property:sys.boot_completed=1\n'
                    '    setprop persist.sys.usb.config mtp,adb\n'
                    '    setprop sys.usb.config mtp,adb\n'
                )
            fd = txt.encode('utf-8')
        entries.append([ino, mode, uid, gid, nlink, mtime, dmaj, dmin, rmaj, rmin, nm, fd])

    if is_boot:
        entries.append([max_ino + 1, 0o100640, 0, 0, 1, 0, 0, 0, 0, 0, 'fstab.zram', FSTAB_ZRAM])

    out = bytearray()
    for ino, mode, uid, gid, nlink, mtime, dmaj, dmin, rmaj, rmin, nm, fd in entries:
        nb = nm.encode('utf-8') + b'\x00'
        out += f'070701{ino:08x}{mode:08x}{uid:08x}{gid:08x}{nlink:08x}{mtime:08x}{len(fd):08x}{dmaj:08x}{dmin:08x}{rmaj:08x}{rmin:08x}{len(nb):08x}{0:08x}'.encode('ascii') + nb
        while len(out) % 4:
            out += b'\x00'
        out += fd
        while len(out) % 4:
            out += b'\x00'
    nb = b'TRAILER!!!\x00'
    out += f'070701{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(nb):08x}{0:08x}'.encode('ascii') + nb
    while len(out) % 512:
        out += b'\x00'
    new_rd = gzip.compress(bytes(out), compresslevel=9)

    t60_cmd = (
        b'console=ttyHSL0,115200,n8 androidboot.console=ttyHSL0 androidboot.selinux=permissive '
        b'androidboot.hardware=qcom user_debug=30 msm_rtb.filter=0x3F ehci-hcd.park=3 '
        b'androidboot.bootdevice=7824900.sdhci lpm_levels.sleep_disabled=1 buildvariant=userdebug'
    )
    sha = hashlib.sha1()
    sha.update(zimage); sha.update(struct.pack('<I', len(zimage)))
    sha.update(new_rd); sha.update(struct.pack('<I', len(new_rd)))
    sha.update(b''); sha.update(struct.pack('<I', 0))
    sha.update(qcdt); sha.update(struct.pack('<I', len(qcdt)))
    img_id = sha.digest() + b'\x00' * 12

    hdr = bytearray(2048)
    struct.pack_into('<8s10I16s512s32s', hdr, 0,
        b'ANDROID!', len(zimage), 0x80008000, len(new_rd), 0x82000000,
        0, 0x80f00000, 0x80000100, 2048, len(qcdt), 0,
        b'', t60_cmd.ljust(512, b'\x00'), img_id
    )
    final = bytes(hdr) + pad2k(zimage) + pad2k(new_rd) + pad2k(qcdt)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    open(out_path, 'wb').write(final)
    mode_tag = 'DEBUG-ADB' if debug_adb else 'RELEASE-SECURE'
    print(f'Built {out_path} [{mode_tag}]: {len(final)} bytes ({len(final)/1024/1024:.2f} MiB)')


def main():
    ap = argparse.ArgumentParser(description='Pack Turkcell T60 (P839T60) Android 9 boot & recovery images')
    ap.add_argument('--zimage', required=True, help='Compiled Linux 3.10.108 zImage')
    ap.add_argument('--qcdt', required=True, help='Built t60_full_qcdt.img')
    ap.add_argument('--rom-zip', required=True, help='Base /e/OS 0.23-p p839f30 ZIP containing boot.img & recovery.img')
    ap.add_argument('--out-dir', default='./images', help='Output directory for boot & recovery images')
    ap.add_argument('--debug-adb', action='store_true',
                    help='Development only: force insecure root ADB in ramdisk (do NOT use for releases)')
    args = ap.parse_args()

    zimage = open(args.zimage, 'rb').read()
    qcdt = open(args.qcdt, 'rb').read()

    gz_off = zimage.find(b'\x1f\x8b\x08')
    raw = zlib.decompress(zimage[gz_off:], 16 + zlib.MAX_WBITS)
    for m in re.findall(rb'Linux version [^\x00]{10,120}', raw):
        print('KERNEL:', m.decode('ascii', 'ignore'))
    assert raw.count(b'goodix') > 0 and raw.count(b'gt9xx') > 0, 'GT9xx driver missing from zImage!'
    assert raw.count(b'hwbinder') > 0, 'hwbinder missing from zImage!'

    with zipfile.ZipFile(args.rom_zip) as z:
        pack_img(z.read('boot.img'), zimage, qcdt, os.path.join(args.out_dir, 'boot_t60_android9.img'), True, args.debug_adb)
        pack_img(z.read('recovery.img'), zimage, qcdt, os.path.join(args.out_dir, 'recovery_t60_android9.img'), False, args.debug_adb)


if __name__ == '__main__':
    main()
