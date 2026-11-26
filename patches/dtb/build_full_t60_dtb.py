#!/usr/bin/env python3
"""Build a unified Android 9 Device Tree Blob (QCDT v3) for Turkcell T60 (P839T60).

Starts from the ZTE Blade S6 (p839f30) Linux 3.10.108 DTB inside boot.img and
transplants the five hardware-specific nodes from stock Turkcell T60 dt.img:
  1. Display: OTM1284A CPT 720p DSI panel (default primary panel)
  2. Touchscreen: Goodix GT9xx on i2c@78b9000 + 3 capacitive keys + clean sleep
  3. Notification / Home LED: AW2013 breathing LED moved to i2c@78ba000
  4. Camera Flash: Free GPIO 36 from cwstm32 so LM3642 flash owns pin gp-36
  5. Front Camera (qcom,camera@1): Restore T60 GPIO 33 (CAM_STANDBY1) & gpio-standby
"""
import argparse
import copy
import os
import struct


def parse_fdt_tree(dtb):
    magic, totalsize, off_struct, off_strings, off_rsvmap, version, last_comp, boot_cpuid, sz_strings, sz_struct = struct.unpack('>10I', dtb[:40])
    assert magic == 0xd00dfeed
    rsvmap = dtb[off_rsvmap:off_struct]

    def get_str(off):
        end = dtb.index(b'\x00', off_strings + off)
        return dtb[off_strings + off:end].decode('ascii')

    pos = off_struct
    root = None
    stack = []
    while pos < off_struct + sz_struct:
        tok = struct.unpack('>I', dtb[pos:pos+4])[0]
        pos += 4
        if tok == 1:
            end = dtb.index(b'\x00', pos)
            name = dtb[pos:end].decode('ascii')
            pos = (end + 4) & ~3
            node = {'name': name, 'props': [], 'children': []}
            if stack:
                stack[-1]['children'].append(node)
            else:
                root = node
            stack.append(node)
        elif tok == 2:
            stack.pop()
        elif tok == 3:
            plen, nameoff = struct.unpack('>II', dtb[pos:pos+8])
            pos += 8
            val = dtb[pos:pos+plen]
            pos = (pos + plen + 3) & ~3
            stack[-1]['props'].append([get_str(nameoff), val])
        elif tok == 9:
            break
    return {'header': (version, last_comp, boot_cpuid), 'rsvmap': rsvmap, 'root': root}


def serialize_fdt_tree(tree):
    strings = bytearray()
    str_map = {}

    def add_str(s):
        if s not in str_map:
            str_map[s] = len(strings)
            strings.extend(s.encode('ascii') + b'\x00')
        return str_map[s]

    sbuf = bytearray()

    def emit_node(node):
        sbuf.extend(struct.pack('>I', 1))
        sbuf.extend(node['name'].encode('ascii') + b'\x00')
        while len(sbuf) % 4:
            sbuf.append(0)
        for k, v in node['props']:
            sbuf.extend(struct.pack('>III', 3, len(v), add_str(k)))
            sbuf.extend(v)
            while len(sbuf) % 4:
                sbuf.append(0)
        for ch in node['children']:
            emit_node(ch)
        sbuf.extend(struct.pack('>I', 2))

    emit_node(tree['root'])
    sbuf.extend(struct.pack('>I', 9))
    version, last_comp, boot_cpuid = tree['header']
    rsvmap = tree['rsvmap']
    off_rsvmap = 40
    if len(rsvmap) < 16:
        rsvmap = b'\x00' * 16
    off_struct = off_rsvmap + len(rsvmap)
    while off_struct % 4:
        rsvmap += b'\x00'
        off_struct += 1
    off_strings = off_struct + len(sbuf)
    totalsize = off_strings + len(strings)
    hdr = struct.pack('>10I', 0xd00dfeed, totalsize, off_struct, off_strings, off_rsvmap, version, last_comp, boot_cpuid, len(strings), len(sbuf))
    return hdr + rsvmap + bytes(sbuf) + bytes(strings)


def find_node(root, path):
    cur = root
    for part in [p for p in path.split('/') if p]:
        cur = next((c for c in cur['children'] if c['name'] == part), None)
        if not cur:
            return None
    return cur


def get_prop(node, key):
    for k, v in node['props']:
        if k == key:
            return v
    return None


def set_prop(node, key, val):
    for p in node['props']:
        if p[0] == key:
            p[1] = val
            return
    node['props'].append([key, val])


def remove_child(parent, name):
    parent['children'] = [c for c in parent['children'] if c['name'] != name]


def extract_first_fdt(blob):
    off = blob.find(b'\xd0\x0d\xfe\xed')
    assert off != -1, "No FDT magic (0xd00dfeed) found!"
    sz = struct.unpack('>I', blob[off+4:off+8])[0]
    return blob[off:off+sz]


def main():
    ap = argparse.ArgumentParser(description="Build Turkcell T60 (P839T60) Android 9 QCDT image")
    ap.add_argument("--stock-dt", required=True, help="Stock Turkcell T60 dt.img (or stock boot.img)")
    ap.add_argument("--base-boot", required=True, help="Base /e/OS or LineageOS 16.0 p839f30 boot.img")
    ap.add_argument("--out", default="./work/t60_full_qcdt.img", help="Output QCDT image path")
    args = ap.parse_args()

    t60_tree = parse_fdt_tree(extract_first_fdt(open(args.stock_dt, 'rb').read()))

    eos_b = open(args.base_boot, 'rb').read()
    k_sz = struct.unpack('<I', eos_b[8:12])[0]
    kd = eos_b[2048:2048+k_sz]
    eos_tree = parse_fdt_tree(extract_first_fdt(kd))

    # 1. DISPLAY: Transplant OTM1284A CPT 720p panel as default primary panel
    eos_dsi = find_node(eos_tree['root'], '/soc/qcom,mdss_dsi@1a98000')
    eos_mdp = find_node(eos_tree['root'], '/soc/qcom,mdss_mdp@1a00000')
    eos_dsi0_ph = get_prop(eos_dsi, 'phandle')
    eos_pref_ph = get_prop(eos_dsi, 'qcom,dsi-pref-prim-pan')
    for ch in eos_mdp['children']:
        ph = get_prop(ch, 'phandle') or get_prop(ch, 'linux,phandle')
        if ph == eos_pref_ph:
            set_prop(ch, 'phandle', struct.pack('>I', 0x7ffe))
            set_prop(ch, 'linux,phandle', struct.pack('>I', 0x7ffe))

    new_otm = copy.deepcopy(find_node(t60_tree['root'], '/soc/qcom,mdss_mdp@1a00000/qcom,mdss_dsi_otm1284a_cpt_720p_video'))
    set_prop(new_otm, 'qcom,mdss-dsi-panel-controller', eos_dsi0_ph)
    set_prop(new_otm, 'phandle', eos_pref_ph)
    set_prop(new_otm, 'linux,phandle', eos_pref_ph)
    eos_mdp['children'].append(new_otm)
    print('1. Added OTM1284A CPT 720p DSI panel')

    # 2. TOUCHSCREEN: Replace Blade S6 synaptics@2c with T60 goodix@14
    eos_i2c5 = find_node(eos_tree['root'], '/soc/i2c@78b9000')
    remove_child(eos_i2c5, 'synaptics@2c')
    new_gt9 = copy.deepcopy(find_node(t60_tree['root'], '/soc/i2c@78b9000/goodix@14'))
    eos_pinctrl = find_node(eos_tree['root'], '/soc/pinctrl@1000000')
    t60_gt_pin = copy.deepcopy(find_node(t60_tree['root'], '/soc/pinctrl@1000000/gt9xx_int_pin'))
    eos_ts_pin = find_node(eos_tree['root'], '/soc/pinctrl@1000000/pmx_ts_int_active')
    if eos_ts_pin and get_prop(eos_ts_pin, 'qcom,pins'):
        set_prop(t60_gt_pin, 'qcom,pins', get_prop(eos_ts_pin, 'qcom,pins'))
    for ch in t60_gt_pin['children']:
        if ch['name'] == 'gt9xx_int_default':
            set_prop(ch, 'phandle', struct.pack('>I', 0x7ffa))
            set_prop(ch, 'linux,phandle', struct.pack('>I', 0x7ffa))
        elif ch['name'] == 'gt9xx_int_sleep':
            for p in ch['props']:
                if p[0] == 'drive-strengsh':
                    p[0] = 'drive-strength'
            set_prop(ch, 'phandle', struct.pack('>I', 0x7ffb))
            set_prop(ch, 'linux,phandle', struct.pack('>I', 0x7ffb))
    eos_pinctrl['children'].append(t60_gt_pin)
    set_prop(new_gt9, 'pinctrl-0', struct.pack('>I', 0x7ffa))
    set_prop(new_gt9, 'pinctrl-1', struct.pack('>I', 0x7ffb))
    set_prop(new_gt9, 'goodix,have-touch-key', b'')
    new_gt9['props'] = [p for p in new_gt9['props'] if p[0] not in ('goodix,slide-wakeup', 'goodix,dbl_clk_wakeup')]
    vcc_i2c = get_prop(new_gt9, 'vcc_i2c-supply')
    if vcc_i2c:
        set_prop(new_gt9, 'vcc-i2c-supply', vcc_i2c)
    eos_i2c5['children'].append(new_gt9)
    print('2. Configured Goodix GT9xx touch + 3 capacitive keys + clean low-power sleep')

    # 3. HOME BREATHING LED: Move AW2013 to T60 i2c@78ba000
    eos_i2c2 = find_node(eos_tree['root'], '/soc/i2c@78b6000')
    eos_i2c6 = find_node(eos_tree['root'], '/soc/i2c@78ba000')
    if eos_i2c2 and eos_i2c6:
        eos_led = copy.deepcopy(find_node(eos_tree['root'], '/soc/i2c@78b6000/aw2013@45'))
        remove_child(eos_i2c2, 'aw2013@45')
        remove_child(eos_i2c6, 'nfc-nci@e')
        if eos_led:
            eos_i2c6['children'].append(eos_led)
            print('3. Moved AW2013 breathing LED to i2c@78ba000')

    # 4. CAMERA LED FLASH: Free GPIO 36 from cwstm32 for LM3642 flash
    eos_cwstm = find_node(eos_tree['root'], '/soc/i2c@78b6000/cwstm32@3a')
    if eos_cwstm:
        eos_cwstm['props'] = [p for p in eos_cwstm['props'] if p[0] != 'cwstm,compass-gpio']
    eos_cwstm_pin = find_node(eos_tree['root'], '/soc/pinctrl@1000000/cwstm_mcu')
    if eos_cwstm_pin:
        pins_raw = get_prop(eos_cwstm_pin, 'qcom,pins')
        if pins_raw and len(pins_raw) % 8 == 0:
            pairs = [struct.unpack('>II', pins_raw[i:i+8]) for i in range(0, len(pins_raw), 8)]
            filtered = [pair for pair in pairs if pair[1] != 0x24]
            set_prop(eos_cwstm_pin, 'qcom,pins', b''.join(struct.pack('>II', a, b) for a, b in filtered))
            set_prop(eos_cwstm_pin, 'qcom,num-grp-pins', struct.pack('>I', len(filtered)))
            print(f'4. Freed GPIO 36 from cwstm_mcu ({len(pairs)} -> {len(filtered)} pins)')

    # 5. FRONT CAMERA (qcom,camera@1): Restore T60 GPIO 33 (CAM_STANDBY1) & gpio-standby
    t60_cam1 = find_node(t60_tree['root'], '/soc/qcom,cci@1b0c000/qcom,camera@1')
    eos_cam1 = find_node(eos_tree['root'], '/soc/qcom,cci@1b0c000/qcom,camera@1')
    if t60_cam1 and eos_cam1:
        for key in [
            'gpios', 'qcom,gpio-reset', 'qcom,gpio-standby', 'qcom,gpio-vdig', 'qcom,gpio-vana',
            'qcom,gpio-req-tbl-num', 'qcom,gpio-req-tbl-flags', 'qcom,gpio-req-tbl-label',
        ]:
            val = get_prop(t60_cam1, key)
            if val is not None:
                set_prop(eos_cam1, key, val)
        print('5. Restored T60 front camera (qcom,camera@1) GPIO 33 & gpio-standby')

    patched_dtb = serialize_fdt_tree(eos_tree)
    rt = parse_fdt_tree(patched_dtb)
    assert find_node(rt['root'], '/soc/qcom,mdss_mdp@1a00000/qcom,mdss_dsi_otm1284a_cpt_720p_video') is not None
    assert find_node(rt['root'], '/soc/i2c@78b9000/goodix@14') is not None
    assert find_node(rt['root'], '/soc/i2c@78ba000/aw2013@45') is not None

    pad2k = lambda x: x if len(x) % 2048 == 0 else x + b'\x00' * (2048 - len(x) % 2048)
    dtb_p = pad2k(patched_dtb)
    qcdt = bytearray(2048)
    struct.pack_into('<4sII', qcdt, 0, b'QCDT', 3, 3)
    for i, chip in enumerate([239, 241, 263]):
        struct.pack_into('<10I', qcdt, 12 + i*40, chip, 0x8, 0, 0, 0, 0, 0, 0, 2048, len(dtb_p))

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    open(args.out, 'wb').write(bytes(qcdt) + dtb_p)
    print(f'Wrote {args.out} ({len(qcdt) + len(dtb_p)} bytes, round-trip verified)')


if __name__ == '__main__':
    main()
