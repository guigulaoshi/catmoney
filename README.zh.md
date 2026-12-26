<h1><img src="icon.svg" width="48" align="center" alt=""> CatMoney 游戏钞</h1>

<img alt="两种风格的游戏钞：雕版风的 20 元和现代彩钞风的 100 元" src="docs/images/hero.png">

**在家就能给孩子打印、裁开玩的定制玩具钞票。**

只要告诉 Agent 你想要哪几种面额、银行叫什么名字，它就能排好一张双面 Letter 纸（一张 10 张钞票），先发预览给你看，你满意了再打印。正反面都已经精准对好位，打出来中间竖着裁一刀、横着裁四刀，直接就是一叠整整齐齐的玩具钞票。

免费开源（MIT）· 通用 Agent 技能，支持 Claude Code、Codex、Antigravity 等各类 Agent App；装在 [猫窝 CatBox](https://github.com/guigulaoshi/catbox) 里还可以在预览页直接点一下打印

## 快速上手

直接对你的 Agent 说：

> 把 github.com/guigulaoshi/catmoney 装成技能，然后给孩子做一张「快乐银行」的游戏钞，先给我看预览。

## 默认自带原创图案，也能换成孩子喜欢的风格

<img alt="一整套六种面额的现代彩钞，从 1 到 100" src="docs/images/notes.png">

自带六种面额：1、5、10、20、50、100。默认全由代码原创绘制，每种面额都有不一样的配色、花纹和小猫图案。如果想印孩子喜欢的卡通角色或主题，可以让 Agent 先把正反面底图画好，再交给它自动排版和打印（上面展示的这两套就是这么做出来的）。每张钞票上都清楚印着 PLAY MONEY 和 NOT LEGAL TENDER。

<sub>示例图中的角色版权归原作者所有，仅作效果展示；本仓库的 MIT 许可仅适用于代码部分。</sub>

## 省心打印，不怕裁歪

<img alt="一整张纸：三张超大钞票，带裁切线" src="docs/images/sheet-front.png" width="420">

一张 Letter 纸可以拼 10 张常规大小，也可以像上图这样拼 3 张超大号的。打印时选「100% 原尺寸」「双面打印（长边翻转）」就行。背景特意往裁切线外面多印了一圈，打印机稍微走偏一点也不会裁出白边；如果家里打印机偏差比较明显，可以先打一张自带的校准纸，把背面位置微调对齐。

## 提前准备

电脑上需要 Python 3 和 `reportlab`，如果要生成预览图再多装一个 `pymupdf`（`pip install reportlab pymupdf`；系统不让直接装，就先 `python3 -m venv .venv`，再用 `.venv/bin/python -m pip install reportlab pymupdf` 装，之后的 `python3` 都换成 `.venv/bin/python`；Windows 上是 `.venv\Scripts\python`）。另外需要一台支持双面打印的打印机和 Letter 纸（A4 纸稍微窄一点，两边会被裁掉一点）。

不经 Agent、自己在终端里跑：

```bash
python3 scripts/play_money.py play-money.pdf --bank "BANK OF PLAY" --mix 1:4,5:3,10:2,20:1
```

`--mix` 写「面额:张数」；`--calibrate` 打校准纸。全部参数见 [SKILL.md](SKILL.md)。

[使用说明](SKILL.md) · [English](README.md) · [MIT 许可](LICENSE)
