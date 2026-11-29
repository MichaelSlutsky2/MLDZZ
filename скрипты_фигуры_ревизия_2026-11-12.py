#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Схема отбора корпуса (PRISMA-подобная) — чёрно-белый академический стиль."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "фигуры_2010_2025", "схема_отбора.jpg")

plt.rcParams.update({
    "font.size": 9,
    "font.family": "DejaVu Serif",
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.facecolor": "white",
})

BLACK = "#000000"


def box(x, y, w, h, text, fontsize=8.5):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="square,pad=0.02",
        linewidth=1.0, edgecolor=BLACK, facecolor="white",
    )
    ax.add_patch(patch)
    ax.text(x + 0.15, y + h / 2, text, ha="left", va="center",
            fontsize=fontsize, linespacing=1.3, color=BLACK)


def note_box(x, y, w, h, text, fontsize=8):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="square,pad=0.02",
        linewidth=0.9, edgecolor=BLACK, facecolor="white",
    )
    ax.add_patch(patch)
    ax.text(x + 0.15, y + h / 2, text, ha="left", va="center",
            fontsize=fontsize, linespacing=1.3, color=BLACK)


def arrow(x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=BLACK, lw=0.9,
                                shrinkA=0, shrinkB=0, mutation_scale=12))


def stage(x, y, text):
    ax.text(x, y, text, ha="right", va="center", fontsize=8.5,
            color=BLACK)


fig, ax = plt.subplots(figsize=(7.6, 5.8))
ax.set_xlim(0, 12)
ax.set_ylim(0, 10)
ax.axis("off")

# Основной поток (левый столбец)
cx, w, h = 1.6, 4.4, 0.95
xm = cx + w / 2

box(cx, 8.3, w, h, "9 запросов к OpenAlex Works API\n(2010–2026)")
box(cx, 6.7, w, h, "19 464 уникальные записи\n(дедупликация по DOI / OpenAlex ID)")
box(cx, 5.15, w, h, "14 705 работ за 2010–2025")
box(cx, 3.45, w, 1.25, "1 808 работ — лесной\nML-поднабор\n(−12 704 лексика; −181 аннотации;\n−5 нелесных; −7 дублей)", fontsize=8.2)
box(cx, 1.8, w, 1.1, "32 работы за 2010–2014\n149 за 2015–2019\n1 627 за 2020–2025")

arrow(xm, 8.3, xm, 7.65)
arrow(xm, 6.7, xm, 6.1)
arrow(xm, 5.15, xm, 4.65)
arrow(xm, 3.45, xm, 2.9)

stage(cx - 0.18, 8.78, "Идентификация")
stage(cx - 0.18, 6.42, "Скрининг")
stage(cx - 0.18, 4.08, "Включено")

# Примечания об исключениях (правый столбец)
note_box(6.9, 6.55, 4.4, 0.9, "Исключён 2026 год: 4 759\n(год неполный)")
arrow(cx + w, 7.18, 6.9, 7.0)

note_box(6.9, 3.95, 4.4, 1.8,
         "Исключено 12 704 работы:\n"
         "11 045 — нет лесного термина\n"
         "688 — нет ML-термина\n"
         "971 — ни того, ни другого")
arrow(cx + w, 5.63, 6.9, 4.85)

fig.tight_layout()
fig.savefig(OUT, format="jpg", pil_kwargs={"quality": 95})
print(OUT)
