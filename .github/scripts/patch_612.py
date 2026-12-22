import os
import pathlib

tag = os.environ["TARGET_KERNEL_TAG"]

if tag != "armbian-default":
    # 1. Bump KERNELBRANCH in meson_common.inc
    inc = pathlib.Path("config/sources/families/include/meson_common.inc")
    s = inc.read_text()
    old = 'declare -g KERNELBRANCH="tag:v6.12.28"'
    assert old in s, f"Expected line not found in {inc}"
    s = s.replace(old, f'declare -g KERNELBRANCH="tag:{tag}"', 1)
    inc.write_text(s)
    print(f"Updated {inc} -> tag:{tag}")

    # 2. Update 0057 VCLK patch for Linux 6.12.32+ Hz/u64 DRM API
    p = pathlib.Path("patch/kernel/archive/meson-6.12/0057-drm-meson-Meson8-Meson8b-Meson8m2-VCLK-HACK.patch")
    t = p.read_text()

    replacements = [
        (
            "meson_vclk_dmt_supported_freq(struct meson_drm *priv, unsigned int freq)",
            "meson_vclk_dmt_supported_freq(struct meson_drm *priv, unsigned long long freq)",
        ),
        (
            "meson_vclk_vic_supported_freq(struct meson_drm *priv, unsigned int phy_freq,",
            "meson_vclk_vic_supported_freq(struct meson_drm *priv, unsigned long long phy_freq,",
        ),
        (
            "void meson_vclk_setup(struct meson_drm *priv, unsigned int target,\n \t\t      unsigned int phy_freq, unsigned int vclk_freq,\n \t\t      unsigned int venc_freq, unsigned int dac_freq,",
            "void meson_vclk_setup(struct meson_drm *priv, unsigned int target,\n \t\t      unsigned long long phy_freq, unsigned long long vclk_freq,\n \t\t      unsigned long long venc_freq, unsigned long long dac_freq,",
        ),
        (
            "+\t\t\t\t\t unsigned int rate_khz)",
            "+\t\t\t\t\t unsigned long long rate_hz)",
        ),
        (
            "+\tret = clk_set_rate_exclusive(clk, rate_khz * 1000UL);",
            "+\tret = clk_set_rate_exclusive(clk, (unsigned long)rate_hz);",
        ),
        (
            "+\t\t\t\t bool hdmi_use_enci, unsigned int phy_freq,\n+\t\t\t\t unsigned int dac_freq, unsigned int venc_freq)",
            "+\t\t\t\t bool hdmi_use_enci, unsigned long long phy_freq,\n+\t\t\t\t unsigned long long dac_freq, unsigned long long venc_freq)",
        ),
        (
            '"Failed to set TMDS clock to %ukHz: %d\\n"',
            '"Failed to set TMDS clock to %lluHz: %d\\n"',
        ),
        (
            '"Failed to set VENC clock to %ukHz while TMDS clock is %ukHz: %d\\n"',
            '"Failed to set VENC clock to %lluHz while TMDS clock is %lluHz: %d\\n"',
        ),
        (
            '"Failed to set pixel clock to %ukHz while TMDS clock is %ukHz: %d\\n"',
            '"Failed to set pixel clock to %lluHz while TMDS clock is %lluHz: %d\\n"',
        ),
        (
            '"Failed to re-enable the VENC clock at %ukHz: %d\\n"',
            '"Failed to re-enable the VENC clock at %lluHz: %d\\n"',
        ),
        (
            '"Failed to re-enable the pixel clock at %ukHz: %d\\n"',
            '"Failed to re-enable the pixel clock at %lluHz: %d\\n"',
        ),
        (
            "+\t\tif (target == MESON_VCLK_TARGET_CVBS)\n+\t\t\tphy_freq = 1296000;",
            "+\t\tif (target == MESON_VCLK_TARGET_CVBS)\n+\t\t\tphy_freq = 1296000000ULL;",
        ),
        (
            '+\t\tdev_err(priv->dev, "%s(target: %u, phy: %u, dac: %u, venc: %u, hdmi_use_enci: %u)\\n", __func__, target, phy_freq, dac_freq, venc_freq, hdmi_use_enci);',
            '+\t\tdev_dbg(priv->dev, "%s(target: %u, phy: %lluHz, dac: %lluHz, venc: %lluHz, hdmi_use_enci: %u)\\n", __func__, target, phy_freq, dac_freq, venc_freq, hdmi_use_enci);',
        ),
    ]

    for old_s, new_s in replacements:
        if old_s not in t:
            raise SystemExit(f"Pattern not found in {p}:\n{old_s}")
        t = t.replace(old_s, new_s, 1)

    p.write_text(t)
    print(f"Successfully patched {p}")

    # 3. Update 0052 HDMI PHY frequency limits from kHz to Hz for v6.12.123
    p52 = pathlib.Path("patch/kernel/archive/meson-6.12/0052-drm-meson-Describe-the-HDMI-PHY-frequency-limits-of-.patch")
    t52 = p52.read_text()
    assert ".max_hdmi_phy_freq = 2976000," in t52
    assert ".max_hdmi_phy_freq = 1650000," in t52
    t52 = t52.replace(".max_hdmi_phy_freq = 2976000,", ".max_hdmi_phy_freq = 2976000000ULL,", 1)
    t52 = t52.replace(".max_hdmi_phy_freq = 1650000,", ".max_hdmi_phy_freq = 1650000000,", 1)
    p52.write_text(t52)
    print(f"Successfully patched {p52}")

    # 4. Drop CVE patch already merged in v6.12.123
    cve = pathlib.Path("patch/kernel/archive/meson-6.12/fix-CVE-2026-98432.patch")
    if cve.exists():
        cve.unlink()
        print(f"Removed already-applied {cve}")
else:
    print("TARGET_KERNEL_TAG=armbian-default: keeping upstream KERNELBRANCH and VCLK/HDMI patches")

# 5. Force usb0 (far port, c9040000.usb) to host mode in onecloud DTS
# Fixes far-port enumeration failure / hang seen on both 6.1.63 and 6.12.123
# while keeping BootROM USB burning mode unaffected.
dts_patch = pathlib.Path("patch/kernel/archive/meson-6.12/onecloud-0001-add-dts.patch")
td = dts_patch.read_text()
old_hunk = "@@ -0,0 +1,410 @@"
new_hunk = "@@ -0,0 +1,408 @@"
old_usb0 = """+&usb0 {
+\tstatus = "okay";
+\tdr_mode = "otg";
+\tusb-role-switch;
+\trole-switch-default-mode = "host";
+};"""
new_usb0 = """+&usb0 {
+\tstatus = "okay";
+\tdr_mode = "host";
+};"""
assert td.count(old_hunk) == 1, f"Expected 1 hunk header {old_hunk} in {dts_patch}"
assert td.count(old_usb0) == 1, f"Expected 1 &usb0 block in {dts_patch}"
td = td.replace(old_hunk, new_hunk, 1).replace(old_usb0, new_usb0, 1)
dts_patch.write_text(td)
print(f"Successfully patched {dts_patch} (usb0 -> host)")
