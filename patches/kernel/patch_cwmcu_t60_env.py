#!/usr/bin/env python3
"""Expose Turkcell T60 environmental sensors (Barometer, Ambient Temp, Humidity)
via /sys/class/input/input0/t60_env in Cywee STM32 sensor hub driver (CwMcuSensor.c).
"""
import argparse
import os
import sys

parser = argparse.ArgumentParser(description="Patch CwMcuSensor.c with t60_env sysfs node")
parser.add_argument("--kernel-dir", default=os.environ.get("KERNEL_DIR", "./kernel"))
args = parser.parse_args()

p = os.path.join(args.kernel_dir, "drivers/misc/zte-sensor/CwMcuSensor.c")
src = open(p, "r").read()

if "t60_env_show" in src:
    print("CwMcuSensor.c is already patched with t60_env.")
    sys.exit(0)

helper = '''
/* Turkcell T60 (P839T60) environmental sensors via Cywee STM32 sensor hub:
 *   Reg 0x65 (6 bytes): Barometric pressure [0..1] in 0.1 hPa, barometer temp [4..5] in 0.1 C
 *   Reg 0x9a (6 bytes): Ambient temperature [0..1] in 0.01 C, relative humidity [4..5] in 0.01 %
 */
static ssize_t t60_env_show(struct device *dev, struct device_attribute *attr, char *buf)
{
\tu8 pdata[6] = {0};
\tu8 tdata[6] = {0};
\tu16 press_raw = 0;
\ts16 ptemp_raw = 0;
\ts16 temp_raw = 0;
\tu16 humid_raw = 0;
\tint rp, rt;

\tif (!sensor || sensor->mcu_mode == CW_BOOT || sensor->mcu_status == CW_INVAILD)
\t\treturn -EAGAIN;

\tcwmcu_powermode_switch(SWITCH_POWER_NORMAL, 1);
\trp = CWMCU_i2c_read(sensor, CW_READ_PRESSURE, pdata, 6);
\trt = CWMCU_i2c_read(sensor, 0x9a, tdata, 6);
\tcwmcu_powermode_switch(SWITCH_POWER_NORMAL, 0);

\tif (rp < 0 && rt < 0)
\t\treturn -EIO;

\tif (rp >= 0) {
\t\tpress_raw = ((u16)pdata[1] << 8) | pdata[0];
\t\tptemp_raw = (s16)(((u16)pdata[5] << 8) | pdata[4]);
\t}
\tif (rt >= 0) {
\t\ttemp_raw = (s16)(((u16)tdata[1] << 8) | tdata[0]);
\t\thumid_raw = ((u16)tdata[5] << 8) | tdata[4];
\t}
\treturn snprintf(buf, PAGE_SIZE, "%u %d %u %d\\n",
\t\t\tpress_raw, temp_raw, humid_raw, ptemp_raw);
}

static ssize_t t60_env_store(struct device *dev, struct device_attribute *attr,
\t\t\t     const char *buf, size_t count)
{
\tint en = 0;
\tu8 data = 0;

\tif (!sensor || sensor->mcu_mode == CW_BOOT || sensor->mcu_status == CW_INVAILD)
\t\treturn count;

\tif (sscanf(buf, "%d", &en) != 1)
\t\treturn -EINVAL;

\tif (en)
\t\tsensor->enabled_list |= (1U << CW_PRESSURE);
\telse
\t\tsensor->enabled_list &= ~(1U << CW_PRESSURE);

\tdata = (u8)(sensor->enabled_list & 0xff);
\tcwmcu_powermode_switch(SWITCH_POWER_ENABLE, 1);
\tCWMCU_i2c_write(sensor, CW_ENABLE_REG, &data, 1);
\tcwmcu_powermode_switch(SWITCH_POWER_ENABLE, 0);
\treturn count;
}

static DEVICE_ATTR(t60_env, 0666, t60_env_show, t60_env_store);
'''

anchor1 = "static DEVICE_ATTR(product, 0666, product_show, product_set);"
anchor2 = "\t&dev_attr_product.attr,"
assert anchor1 in src and anchor2 in src, "Expected anchors not found in CwMcuSensor.c!"

src = src.replace(anchor1, anchor1 + "\n" + helper, 1)
src = src.replace(anchor2, anchor2 + "\n\t&dev_attr_t60_env.attr,", 1)
open(p, "w").write(src)
print(f"Patched {p} with /sys/class/input/input0/t60_env")
