<h1><img src="icon.svg" width="48" align="center" alt=""> CatMoney</h1>

<img alt="Two play-money notes in different styles: an engraved twenty and a modern hundred" src="docs/images/hero.png">

**Custom play money for kids that you can print and cut at home.**

Tell your agent which denominations you want and what to name the bank. It lays out a double-sided US Letter sheet of 10 notes, shows you a preview first, and prints it once you give the okay. Fronts and backs are lined up for cutting—one cut down the middle and four across gives you a neat stack of play bills.

MIT licensed · Works as an agent skill in Claude Code, Codex, Antigravity, or any agent app—and inside [CatBox](https://github.com/guigulaoshi/catbox) you can print directly from the preview page

## Quick start

Tell your agent:

> Install github.com/guigulaoshi/catmoney as a skill, then make a sheet of play money for my kids from the "Bank of Play" and show me the preview.

## Built-in art or your kid's favorite theme

<img alt="A full set of six modern-style notes, 1 to 100" src="docs/images/notes.png">

Includes six denominations: 1, 5, 10, 20, 50, and 100. Out of the box, each bill is drawn in code with its own color palette, border pattern, and cat illustration. Want to put your kid's favorite characters or themes on the money? Ask your agent to generate the front and back artwork, and CatMoney handles the layout, alignment, and printing—the two sets shown above were made that way. Every note is clearly marked PLAY MONEY and NOT LEGAL TENDER.

<sub>Any characters shown in the preview photos belong to their respective owners and are shown as examples only. The MIT License applies only to the code.</sub>

## Easy to print and cut

<img alt="A full sheet of three extra-large notes with cut marks" src="docs/images/sheet-front.png" width="420">

Fits 10 standard notes per Letter sheet, or 3 extra-large ones like the sheet above. Print at 100% scale, double-sided, flipping on the long edge. The background extends slightly past the cut lines so minor printer drift won't leave white edges—and if your printer shifts more noticeably, you can print the built-in calibration sheet to nudge the back side into place.

## Requirements

Python 3 with `reportlab`, plus `pymupdf` if you want preview images (`pip install reportlab pymupdf`; if your system blocks that, run `python3 -m venv .venv`, install with `.venv/bin/python -m pip install reportlab pymupdf`, and use `.venv/bin/python` instead of `python3` from then on; on Windows it is `.venv\Scripts\python`). You'll also need a duplex (two-sided) printer and US Letter paper (A4 is slightly narrower and will clip the sides).

To run it yourself without an agent:

```bash
python3 scripts/play_money.py play-money.pdf --bank "BANK OF PLAY" --mix 1:4,5:3,10:2,20:1
```

`--mix` is denomination:count; `--calibrate` prints the alignment sheet. All options are in [SKILL.md](SKILL.md).

[How it works](SKILL.md) · [简体中文](README.zh.md) · [MIT License](LICENSE)
