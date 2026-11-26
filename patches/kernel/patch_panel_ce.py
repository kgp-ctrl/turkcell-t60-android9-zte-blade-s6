#!/usr/bin/env python3
"""Guard empty CEdefault_cmds / CEbright_cmds in mdss_dsi_panel.c for OTM1284A."""
import argparse
import os
import sys

parser = argparse.ArgumentParser(description="Patch mdss_dsi_panel.c CE command guards")
parser.add_argument("--kernel-dir", default=os.environ.get("KERNEL_DIR", "./kernel"))
args = parser.parse_args()

p = os.path.join(args.kernel_dir, "drivers/video/msm/mdss/mdss_dsi_panel.c")
src = open(p, "r").read()

old = '''int  panel_set_enhance(struct mdss_panel_data *pdata, int ce_mode)
{ 
\tstruct mdss_dsi_ctrl_pdata *ctrl = NULL;
\tprintk("zhangjian:%s\\n",__func__);
\tif (pdata == NULL) {
\t\tpr_err("%s: Invalid input data\\n", __func__);
\t\treturn -EINVAL;
\t}
\tctrl = container_of(pdata, struct mdss_dsi_ctrl_pdata,
\t\t\t\tpanel_data);
\tprintk("zhangjian:ce_mode=%d\\n",ce_mode);
\tswitch(ce_mode)
\t{
\t\tcase CE_DEFAULT:
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEdefault_cmds);
\t\t\tbreak;
\t\tcase CE_BRIGHT:
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEbright_cmds);
\t\t\tbreak;\t\t
\t\tdefault:
\t\t\tbreak;
\t}
\treturn 0;
}
int  panel_set_CEenhance(int ce_mode)
{ 
\tstruct mdss_dsi_ctrl_pdata *ctrl = NULL;
\tprintk("zhangjian:%s\\n",__func__);
\tctrl = g_ctrl_pdata;
\tif (ctrl == NULL) {
\t\tpr_err("%s: Invalid input ctrldata\\n", __func__);
\t\treturn -EINVAL;
\t}
\t
\tprintk("zhangjian:ce_mode=%d\\n",ce_mode);
\tswitch(ce_mode)
\t{
\t\tcase CE_DEFAULT:
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEdefault_cmds);
\t\t\tbreak;
\t\tcase CE_BRIGHT:
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEbright_cmds);
\t\t\tbreak;\t\t
\t\tdefault:
\t\t    mdss_dsi_panel_cmds_send(ctrl, &ctrl->CEdefault_cmds);
\t\t\tbreak;
\t}
\treturn 0;
}'''

new = '''int  panel_set_enhance(struct mdss_panel_data *pdata, int ce_mode)
{
\tstruct mdss_dsi_ctrl_pdata *ctrl = NULL;
\tpr_debug("panel_set_enhance: ce_mode=%d\\n", ce_mode);
\tif (pdata == NULL) {
\t\tpr_err("%s: Invalid input data\\n", __func__);
\t\treturn -EINVAL;
\t}
\tctrl = container_of(pdata, struct mdss_dsi_ctrl_pdata,
\t\t\t\tpanel_data);
\tswitch (ce_mode) {
\tcase CE_DEFAULT:
\t\tif (ctrl->CEdefault_cmds.cmd_cnt)
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEdefault_cmds);
\t\tbreak;
\tcase CE_BRIGHT:
\t\tif (ctrl->CEbright_cmds.cmd_cnt)
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEbright_cmds);
\t\tbreak;
\tdefault:
\t\tbreak;
\t}
\treturn 0;
}
int  panel_set_CEenhance(int ce_mode)
{
\tstruct mdss_dsi_ctrl_pdata *ctrl = NULL;
\tpr_debug("panel_set_CEenhance: ce_mode=%d\\n", ce_mode);
\tctrl = g_ctrl_pdata;
\tif (ctrl == NULL) {
\t\tpr_err("%s: Invalid input ctrldata\\n", __func__);
\t\treturn -EINVAL;
\t}
\tswitch (ce_mode) {
\tcase CE_DEFAULT:
\t\tif (ctrl->CEdefault_cmds.cmd_cnt)
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEdefault_cmds);
\t\tbreak;
\tcase CE_BRIGHT:
\t\tif (ctrl->CEbright_cmds.cmd_cnt)
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEbright_cmds);
\t\tbreak;
\tdefault:
\t\tif (ctrl->CEdefault_cmds.cmd_cnt)
\t\t\tmdss_dsi_panel_cmds_send(ctrl, &ctrl->CEdefault_cmds);
\t\tbreak;
\t}
\treturn 0;
}'''

if old in src:
    open(p, "w").write(src.replace(old, new, 1))
    print(f"Patched panel CE guards in {p}")
elif "if (ctrl->CEdefault_cmds.cmd_cnt)" in src:
    print("mdss_dsi_panel.c is already patched.")
else:
    raise SystemExit("ERROR: target block not found in mdss_dsi_panel.c")
