#!/usr/bin/env python3
"""Patch Goodix GT9xx touchscreen driver (gt9xx.c) for Turkcell T60 (P839T60).

Fixes:
  1. NULL pointer dereference in gtp_init_panel() when !driver_send_cfg
  2. NULL pointer dereference in gtp_check_product_id() when DT omits goodix,product-id
  3. Missing IRQF_ONESHOT on threaded IRQ with NULL primary handler
  4. Unchecked regulator_put() on IS_ERR regulators in goodix_power_deinit()
  5. #ifdef CONFIG_GT9XX_TOUCHPANEL_UPDATE guards around gup_* calls
  6. Probe error-unwind and remove() wrong sysfs kobj + input_dev double-free
  7. Uncomment obj-$(CONFIG_TOUCHSCREEN_GT9XX) += gt9xx/ in drivers/input/touchscreen/Makefile
"""
import argparse
import os
import re

parser = argparse.ArgumentParser(description="Patch gt9xx.c and touchscreen Makefile for Turkcell T60")
parser.add_argument("--kernel-dir", default=os.environ.get("KERNEL_DIR", "./kernel"),
                    help="Path to ZTE MSM8939 3.10 kernel source tree")
args = parser.parse_args()

# 0. Ensure drivers/input/touchscreen/Makefile compiles gt9xx/ (commented out upstream)
mk_path = os.path.join(args.kernel_dir, "drivers/input/touchscreen/Makefile")
mk_src = open(mk_path, "r").read()
mk_new, mk_cnt = re.subn(
    r"^#(\s*obj-\$\(CONFIG_TOUCHSCREEN_GT9XX\)\s*\+=\s*gt9xx/)",
    r"\1",
    mk_src,
    flags=re.MULTILINE,
)
if mk_cnt > 0:
    open(mk_path, "w").write(mk_new)
    print(f"Enabled gt9xx/ in {mk_path}")
elif re.search(r"^\s*obj-\$\(CONFIG_TOUCHSCREEN_GT9XX\)\s*\+=\s*gt9xx/", mk_src, re.MULTILINE):
    print("drivers/input/touchscreen/Makefile already enables gt9xx/.")
else:
    raise SystemExit(f"ERROR: CONFIG_TOUCHSCREEN_GT9XX entry not found in {mk_path}")

p = os.path.join(args.kernel_dir, "drivers/input/touchscreen/gt9xx/gt9xx.c")
s = open(p, "r").read()

if "GTP DT product_id not set, accepting" in s:
    print("gt9xx.c is already patched.")
    raise SystemExit(0)

# 1. Fix gtp_init_panel() NULL pointer dereference when !driver_send_cfg
old_init_panel = """\t} else { /* DRIVER NOT SEND CONFIG */
\t\tts->gtp_cfg_len = GTP_CONFIG_MAX_LENGTH;
\t\tret = gtp_i2c_read(ts->client, config_data,
\t\t\tts->gtp_cfg_len + GTP_ADDR_LENGTH);
\t\tif (ret < 0) {
\t\t\tdev_err(&client->dev,
\t\t\t\t"Read Config Failed, Using DEFAULT Resolution & INT Trigger!\\n");
\t\t\tts->abs_x_max = GTP_MAX_WIDTH;
\t\t\tts->abs_y_max = GTP_MAX_HEIGHT;
\t\t\tts->int_trigger_type = GTP_INT_TRIGGER;
\t\t}
\t} /* !DRIVER NOT SEND CONFIG */

\tif ((ts->abs_x_max == 0) && (ts->abs_y_max == 0)) {
\t\tts->abs_x_max = (config_data[RESOLUTION_LOC + 1] << 8)
\t\t\t\t+ config_data[RESOLUTION_LOC];
\t\tts->abs_y_max = (config_data[RESOLUTION_LOC + 3] << 8)
\t\t\t\t+ config_data[RESOLUTION_LOC + 2];
\t\tts->int_trigger_type = (config_data[TRIGGER_LOC]) & 0x03;
\t}"""

new_init_panel = """\t} else { /* DRIVER NOT SEND CONFIG */
\t\tts->gtp_cfg_len = GTP_CONFIG_MAX_LENGTH;
\t\tconfig_data = devm_kzalloc(&client->dev,
\t\t\tGTP_CONFIG_MAX_LENGTH + GTP_ADDR_LENGTH, GFP_KERNEL);
\t\tif (!config_data) {
\t\t\tdev_err(&client->dev, "Failed to alloc config_data\\n");
\t\t\tts->abs_x_max = ts->pdata->x_max ? ts->pdata->x_max : GTP_MAX_WIDTH;
\t\t\tts->abs_y_max = ts->pdata->y_max ? ts->pdata->y_max : GTP_MAX_HEIGHT;
\t\t\tts->int_trigger_type = GTP_INT_TRIGGER;
\t\t\treturn 0;
\t\t}
\t\tconfig_data[0] = GTP_REG_CONFIG_DATA >> 8;
\t\tconfig_data[1] = GTP_REG_CONFIG_DATA & 0xff;
\t\tts->config_data = config_data;
\t\tret = gtp_i2c_read(ts->client, config_data,
\t\t\tts->gtp_cfg_len + GTP_ADDR_LENGTH);
\t\tif (ret < 0) {
\t\t\tdev_err(&client->dev,
\t\t\t\t"Read Config Failed, Using DT/DEFAULT Resolution & INT Trigger!\\n");
\t\t\tts->abs_x_max = ts->pdata->x_max ? ts->pdata->x_max : GTP_MAX_WIDTH;
\t\t\tts->abs_y_max = ts->pdata->y_max ? ts->pdata->y_max : GTP_MAX_HEIGHT;
\t\t\tts->int_trigger_type = GTP_INT_TRIGGER;
\t\t}
\t} /* !DRIVER NOT SEND CONFIG */

\tif (config_data && (ts->abs_x_max == 0) && (ts->abs_y_max == 0)) {
\t\tts->abs_x_max = (config_data[RESOLUTION_LOC + 1] << 8)
\t\t\t\t+ config_data[RESOLUTION_LOC];
\t\tts->abs_y_max = (config_data[RESOLUTION_LOC + 3] << 8)
\t\t\t\t+ config_data[RESOLUTION_LOC + 2];
\t\tts->int_trigger_type = (config_data[TRIGGER_LOC]) & 0x03;
\t}
\tif (ts->abs_x_max == 0 || ts->abs_y_max == 0) {
\t\tts->abs_x_max = ts->pdata->x_max ? ts->pdata->x_max : GTP_MAX_WIDTH;
\t\tts->abs_y_max = ts->pdata->y_max ? ts->pdata->y_max : GTP_MAX_HEIGHT;
\t}
\tdev_info(&client->dev, "GTP X_MAX=%u Y_MAX=%u TRIGGER=%u\\n",
\t\tts->abs_x_max, ts->abs_y_max, ts->int_trigger_type);"""

assert old_init_panel in s, "old_init_panel not found!"
s = s.replace(old_init_panel, new_init_panel, 1)

# 2. Fix gtp_check_product_id() NULL pointer dereference when DT omits goodix,product-id
old_pid = """\tdev_info(&client->dev, "Goodix Product ID = %s\\n", product_id);

\tret = strcmp(product_id, ts->pdata->product_id);
\tif (ret != 0)
\t\treturn -EINVAL;"""

new_pid = """\tdev_info(&client->dev, "Goodix Product ID = %s\\n", product_id);

\tif (!ts->pdata->product_id || !ts->pdata->product_id[0]) {
\t\tdev_info(&client->dev, "GTP DT product_id not set, accepting %s\\n", product_id);
\t\treturn 0;
\t}

\tret = strcmp(product_id, ts->pdata->product_id);
\tif (ret != 0)
\t\treturn -EINVAL;"""

assert old_pid in s, "old_pid not found!"
s = s.replace(old_pid, new_pid, 1)

# 3. Fix gtp_request_irq() missing IRQF_ONESHOT for threaded IRQ with NULL primary handler
old_irq = """\tret = request_threaded_irq(ts->client->irq, NULL,
\t\t\tgoodix_ts_irq_handler,
\t\t\tirq_table[ts->int_trigger_type],
\t\t\tts->client->name, ts);"""

new_irq = """\tret = request_threaded_irq(ts->client->irq, NULL,
\t\t\tgoodix_ts_irq_handler,
\t\t\tirq_table[ts->int_trigger_type] | IRQF_ONESHOT,
\t\t\tts->client->name, ts);"""

assert old_irq in s, "old_irq not found!"
s = s.replace(old_irq, new_irq, 1)

# 4. Guard goodix_power_deinit() against IS_ERR regulators
old_deinit = """static int goodix_power_deinit(struct goodix_ts_data *ts)
{
\tregulator_put(ts->vdd);
\tregulator_put(ts->vcc_i2c);
\tregulator_put(ts->avdd);

\treturn 0;
}"""

new_deinit = """static int goodix_power_deinit(struct goodix_ts_data *ts)
{
\tif (!IS_ERR_OR_NULL(ts->vdd))
\t\tregulator_put(ts->vdd);
\tif (!IS_ERR_OR_NULL(ts->vcc_i2c))
\t\tregulator_put(ts->vcc_i2c);
\tif (!IS_ERR_OR_NULL(ts->avdd))
\t\tregulator_put(ts->avdd);

\treturn 0;
}"""

assert old_deinit in s, "old_deinit not found!"
s = s.replace(old_deinit, new_deinit, 1)

# 5. Guard gup_ calls with #ifdef CONFIG_GT9XX_TOUCHPANEL_UPDATE
s = s.replace(
"""\t\tif (config_enabled(CONFIG_GT9XX_TOUCHPANEL_UPDATE)) {
\t\t\tret = gup_update_proc(NULL);
\t\t\tif (ret == FAIL)
\t\t\t\tdev_err(&ts->client->dev,
\t\t\t\t\t\t"Fail to update GTP firmware.\\n");
\t\t}""",
"""#ifdef CONFIG_GT9XX_TOUCHPANEL_UPDATE
\t\tret = gup_update_proc(NULL);
\t\tif (ret == FAIL)
\t\t\tdev_err(&ts->client->dev,
\t\t\t\t\t"Fail to update GTP firmware.\\n");
#endif"""
)
s = s.replace(
"""\t\tif (config_enabled(CONFIG_GT9XX_TOUCHPANEL_UPDATE)) {
\t\t\tret = gup_update_proc(NULL);
\t\t\tif (ret == FAIL)
\t\t\t\tdev_err(&ts->client->dev,
\t\t\t\t"Fail to force update GTP firmware.\\n");
\t\t}""",
"""#ifdef CONFIG_GT9XX_TOUCHPANEL_UPDATE
\t\tret = gup_update_proc(NULL);
\t\tif (ret == FAIL)
\t\t\tdev_err(&ts->client->dev,
\t\t\t"Fail to force update GTP firmware.\\n");
#endif"""
)
s = s.replace(
"""\tif (config_enabled(CONFIG_GT9XX_TOUCHPANEL_UPDATE)) {
\t\tret = gup_init_update_proc(ts);
\t\tif (ret < 0) {
\t\t\tdev_err(&client->dev,
\t\t\t\t\t"GTP Create firmware update thread error.\\n");
\t\t\tgoto exit_power_off;
\t\t}
\t}""",
"""#ifdef CONFIG_GT9XX_TOUCHPANEL_UPDATE
\tret = gup_init_update_proc(ts);
\tif (ret < 0) {
\t\tdev_err(&client->dev,
\t\t\t\t"GTP Create firmware update thread error.\\n");
\t\tgoto exit_power_off;
\t}
#endif"""
)

# 6. Fix probe error unwind NULL deref + double free + wrong sysfs kobj
old_unwind = """exit_free_irq:
\tmutex_destroy(&ts->lock);
#if defined(CONFIG_FB)
\tif (fb_unregister_client(&ts->fb_notif))
\t\tdev_err(&client->dev,
\t\t\t"Error occurred while unregistering fb_notifier.\\n");
#elif defined(CONFIG_HAS_EARLYSUSPEND)
\tunregister_early_suspend(&ts->early_suspend);
#endif
\tif (ts->use_irq)
\t\tfree_irq(client->irq, ts);
\tcancel_work_sync(&ts->work);
\tflush_workqueue(ts->goodix_wq);
\tdestroy_workqueue(ts->goodix_wq);

\tinput_unregister_device(ts->input_dev);
\tif (ts->input_dev) {
\t\tinput_free_device(ts->input_dev);
\t\tts->input_dev = NULL;
\t}
exit_remove_sysfs:
\tsysfs_remove_group(&ts->input_dev->dev.kobj, &gtp_attr_grp);
exit_free_inputdev:
\tkfree(ts->config_data);"""

new_unwind = """exit_remove_sysfs:
\tsysfs_remove_group(&client->dev.kobj, &gtp_attr_grp);
exit_free_irq:
\tmutex_destroy(&ts->lock);
#if defined(CONFIG_FB)
\tif (fb_unregister_client(&ts->fb_notif))
\t\tdev_err(&client->dev,
\t\t\t"Error occurred while unregistering fb_notifier.\\n");
#elif defined(CONFIG_HAS_EARLYSUSPEND)
\tunregister_early_suspend(&ts->early_suspend);
#endif
\tif (ts->use_irq)
\t\tfree_irq(client->irq, ts);
\tcancel_work_sync(&ts->work);
\tflush_workqueue(ts->goodix_wq);
\tdestroy_workqueue(ts->goodix_wq);

\tif (ts->input_dev) {
\t\tinput_unregister_device(ts->input_dev);
\t\tts->input_dev = NULL;
\t}
exit_free_inputdev:"""

assert old_unwind in s, "old_unwind not found!"
s = s.replace(old_unwind, new_unwind, 1)

s = s.replace(
    "sysfs_remove_group(&ts->input_dev->dev.kobj, &gtp_attr_grp);",
    "sysfs_remove_group(&client->dev.kobj, &gtp_attr_grp);"
)
old_rem_inp = """\t\tinput_unregister_device(ts->input_dev);
\t\tif (ts->input_dev) {
\t\t\tinput_free_device(ts->input_dev);
\t\t\tts->input_dev = NULL;
\t\t}"""
new_rem_inp = """\t\tif (ts->input_dev) {
\t\t\tinput_unregister_device(ts->input_dev);
\t\t\tts->input_dev = NULL;
\t\t}"""
assert old_rem_inp in s, "old_rem_inp not found!"
s = s.replace(old_rem_inp, new_rem_inp, 1)

open(p, "w").write(s)
print(f"Successfully patched {p}")
