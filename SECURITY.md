# Security

Please report security problems privately: open the **Security** tab of this repository and choose **Report a vulnerability**. Don't open a public issue for them. Only the latest version gets fixes.

CatMoney is a local script that draws printable play money. It makes no network requests. If you use your own art (`--art-dir`), it stays on your computer.

When you run CatMoney inside CatBox, CatBox's own [security notes](https://github.com/guigulaoshi/catbox/blob/main/SECURITY.md) apply too: installing a template means trusting its code, and agents act without asking unless you switch that on.

---

# 安全

安全问题请私下报告：在本仓库的 **Security** 页点 **Report a vulnerability**，不要公开发 Issue。只有最新版会收到修复。

游戏钞是一个在本机画钞票的脚本，不联网；换自己的底图（`--art-dir`）也只在你电脑上。

在猫窝里用游戏钞时，同样适用猫窝的[安全说明](https://github.com/guigulaoshi/catbox/blob/main/SECURITY.md)：装模板就是信任它的代码；Agent 默认直接动手，可以改成每步先问。
