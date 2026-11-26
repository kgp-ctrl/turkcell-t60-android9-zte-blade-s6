#!/usr/bin/env python3
"""Fix devm_pinctrl_put() use-after-free in msm_led_i2c_trigger.c."""
import argparse
import os
import sys

parser = argparse.ArgumentParser(description="Patch msm_led_i2c_trigger.c UAF")
parser.add_argument("--kernel-dir", default=os.environ.get("KERNEL_DIR", "./kernel"))
args = parser.parse_args()

p = os.path.join(args.kernel_dir, "drivers/media/platform/msm/camera_v2/sensor/flash/msm_led_i2c_trigger.c")
s = open(p, "r").read()
if "fctrl->pinctrl_info.use_pinctrl = false;" in s:
    print("msm_led_i2c_trigger.c is already patched.")
    sys.exit(0)

old = "devm_pinctrl_put(fctrl->pinctrl_info.pinctrl);"
new = "devm_pinctrl_put(fctrl->pinctrl_info.pinctrl);\n\t\t\tfctrl->pinctrl_info.pinctrl = NULL;\n\t\t\tfctrl->pinctrl_info.use_pinctrl = false;"
assert s.count(old) == 2, f"Expected 2 occurrences, got {s.count(old)}"
s = s.replace(old, new)
open(p, "w").write(s)
print(f"Patched 2 UAF sites in {p}")
