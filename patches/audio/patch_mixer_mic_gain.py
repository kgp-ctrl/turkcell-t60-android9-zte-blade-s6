#!/usr/bin/env python3
"""Boost Turkcell T60 (P839T60) internal microphone capture gain in mixer_paths_mtp.xml.

Compensates for missing legacy ACDB TX calibration on Android 9 + Linux 3.10 kernel:
  - Internal mics (ADC1 bottom main + ADC2/ADC3 top secondary):
      Analog PGA:  6 -> 8   (+6 dB)
      Digital DEC: 84 -> 100 (+16 dB)  => +22 dB total clean boost
  - Wired headset mic (ADC2):
      Analog PGA:  6 -> 7   (+3 dB)
      Digital DEC: 84 -> 92 (+8 dB)    => +11 dB moderate boost (avoids close-mic clipping)
"""
import argparse


def patch_xml(src_path, dst_path, dec_gain=100, adc_gain=8):
    txt = open(src_path, "r", encoding="latin-1").read()
    if "<!-- T60_MIC_GAIN_BOOST -->" in txt:
        print("mixer_paths_mtp.xml is already patched.")
        if src_path != dst_path:
            open(dst_path, "w", encoding="latin-1").write(txt)
        return

    replacements = [
        (
            '    <path name="adc1">\n'
            '        <ctl name="DEC1 MUX" value="ADC1" />\n'
            '        <ctl name="MICBIAS CAPLESS Switch" value="1" />\t\n'
            '    </path>',
            f'    <!-- T60_MIC_GAIN_BOOST -->\n'
            f'    <path name="adc1">\n'
            f'        <ctl name="DEC1 MUX" value="ADC1" />\n'
            f'        <ctl name="ADC1 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="DEC1 Volume" value="{dec_gain}" />\n'
            f'        <ctl name="MICBIAS CAPLESS Switch" value="1" />\n'
            f'    </path>'
        ),
        (
            '    <path name="adc3">\n'
            '        <ctl name="DEC1 MUX" value="ADC2" />\n'
            '        <ctl name="ADC2 MUX" value="INP3" />\n'
            '        <ctl name="MICBIAS CAPLESS Switch" value="1" />\n'
            '    </path>',
            f'    <path name="adc3">\n'
            f'        <ctl name="DEC1 MUX" value="ADC2" />\n'
            f'        <ctl name="ADC2 MUX" value="INP3" />\n'
            f'        <ctl name="ADC2 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="ADC3 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="DEC1 Volume" value="{dec_gain}" />\n'
            f'        <ctl name="MICBIAS CAPLESS Switch" value="1" />\n'
            f'    </path>'
        ),
        (
            '    <path name="speaker-mic">\n'
            '        <ctl name="DEC1 MUX" value="ADC2" />\n'
            '        <ctl name="ADC2 MUX" value="INP3" />\n'
            '        <ctl name="MICBIAS CAPLESS Switch" value="1" />\n'
            '    </path>',
            f'    <path name="speaker-mic">\n'
            f'        <ctl name="DEC1 MUX" value="ADC2" />\n'
            f'        <ctl name="ADC2 MUX" value="INP3" />\n'
            f'        <ctl name="ADC2 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="ADC3 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="DEC1 Volume" value="{dec_gain}" />\n'
            f'        <ctl name="MICBIAS CAPLESS Switch" value="1" />\n'
            f'    </path>'
        ),
        (
            '    <path name="headset-mic">\n'
            '        <path name="adc2" />\n'
            '        <ctl name="ADC2 MUX" value="INP2" />\n'
            '        <ctl name="IIR1 INP1 MUX" value="DEC1" />\n'
            '    </path>',
            '    <path name="headset-mic">\n'
            '        <path name="adc2" />\n'
            '        <ctl name="ADC2 MUX" value="INP2" />\n'
            '        <ctl name="ADC2 Volume" value="7" />\n'
            '        <ctl name="DEC1 Volume" value="92" />\n'
            '        <ctl name="IIR1 INP1 MUX" value="DEC1" />\n'
            '    </path>'
        ),
        (
            '    <path name="speaker-dmic-endfire">\n'
            '        <path name="adc1" />\n'
            '        <ctl name="DEC2 MUX" value="ADC2" />\n'
            '        <ctl name="MI2S_TX Channels" value="Two" />\n'
            '        <ctl name="ADC2 MUX" value="INP3" />\n'
            '    </path>',
            f'    <path name="speaker-dmic-endfire">\n'
            f'        <path name="adc1" />\n'
            f'        <ctl name="DEC2 MUX" value="ADC2" />\n'
            f'        <ctl name="MI2S_TX Channels" value="Two" />\n'
            f'        <ctl name="ADC2 MUX" value="INP3" />\n'
            f'        <ctl name="ADC2 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="ADC3 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="DEC2 Volume" value="{dec_gain}" />\n'
            f'    </path>'
        ),
        (
            '    <path name="speaker-dmic-broadside">\n'
            '        <path name="adc3" />\n'
            '        <ctl name="DEC2 MUX" value="ADC1" />\n'
            '        <ctl name="MI2S_TX Channels" value="Two" />\n'
            '    </path>',
            f'    <path name="speaker-dmic-broadside">\n'
            f'        <path name="adc3" />\n'
            f'        <ctl name="DEC2 MUX" value="ADC1" />\n'
            f'        <ctl name="ADC1 Volume" value="{adc_gain}" />\n'
            f'        <ctl name="DEC2 Volume" value="{dec_gain}" />\n'
            f'        <ctl name="MI2S_TX Channels" value="Two" />\n'
            f'    </path>'
        ),
    ]

    for old, new in replacements:
        assert old in txt, f"Expected XML block not found:\n{old}"
        txt = txt.replace(old, new, 1)

    open(dst_path, "w", encoding="latin-1").write(txt)
    print(f"Patched {dst_path} cleanly (ADC={adc_gain}, DEC={dec_gain} => +{(adc_gain-6)*3 + (dec_gain-84)} dB boost).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Boost Turkcell T60 mic capture gain in mixer_paths_mtp.xml")
    ap.add_argument("--src", required=True, help="Source mixer_paths_mtp.xml")
    ap.add_argument("--dst", required=True, help="Output patched mixer_paths_mtp.xml")
    ap.add_argument("--dec-gain", type=int, default=100, help="Digital DEC1/DEC2 volume (84=0 dB, 100=+16 dB)")
    ap.add_argument("--adc-gain", type=int, default=8, help="Analog ADC1/2/3 volume (0..8, 8=+24 dB)")
    args = ap.parse_args()
    patch_xml(args.src, args.dst, args.dec_gain, args.adc_gain)
