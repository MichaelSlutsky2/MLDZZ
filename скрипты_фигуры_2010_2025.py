#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Фигуры для шаблона статьи 2010-2025."""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "данные", "эволюция_2010_2025")
FIG = os.path.join(BASE, "фигуры_2010_2025")
os.makedirs(FIG, exist_ok=True)

plt.rcParams.update({
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "font.family": "DejaVu Sans",
})

YEARS = [str(year) for year in range(2010, 2026)]
PERIODS = ["2010-2014", "2015-2019", "2020-2025"]
COLORS = ["#8B4513", "#1f77b4", "#2ca02c"]


def read_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def fig_growth():
    key = json.load(open(os.path.join(DATA, "ключевые_цифры.json"), encoding="utf-8"))
    values = [key["annual"][year] for year in YEARS]
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    bars = ax.bar(YEARS, values, color="#4C72B0", edgecolor="white", linewidth=0.4)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 8, str(value), ha="center", va="bottom", fontsize=6.5)
    ax.set_ylabel("число работ")
    ax.set_xlabel("год")
    n_total = key["forest_ml_2010_2025"]
    ax.set_title(f"Лесной ML в ДЗЗ: число работ, 2010–2025 (n = {n_total:,}".replace(",", " ") + ")")
    ax.set_ylim(0, max(values) * 1.14)
    ax.grid(axis="y", alpha=0.25, linewidth=0.5)
    ax.tick_params(axis="x", rotation=45)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "рис1_рост_2010_2025.jpg"), format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)


def fig_periods():
    rows = read_csv("периоды_методы.csv")
    data = {}
    for row in rows:
        data.setdefault(row["семейство"], {})[row["период"]] = float(row["доля_%"])

    groups_a = ["RF", "SVM", "GBM/XGBoost", "CNN", "U-Net", "трансформеры"]
    groups_b = ["углерод/биомасса", "прогноз/сценарии", "валидация/неопределённость",
                "Google Earth Engine", "SAR/LiDAR", "временные ряды"]
    labels_a = ["Random Forest", "SVM", "GBM/XGBoost", "CNN", "U-Net", "Трансформеры"]
    labels_b = ["Углерод/\nбиомасса", "Прогноз/\nсценарии", "Валидация/\nнеопр.", "GEE", "SAR/LiDAR", "Временные\nряды"]

    x = np.arange(len(groups_a))
    width = 0.26
    fig, axes = plt.subplots(2, 1, figsize=(6.6, 6.4))
    for ax, groups, labels, title in [
        (axes[0], groups_a, labels_a, "а. Алгоритмы"),
        (axes[1], groups_b, labels_b, "б. Задачи и данные"),
    ]:
        for i, period in enumerate(PERIODS):
            vals = [data[g][period] for g in groups]
            bars = ax.bar(x + (i - 1) * width, vals, width, label=period, color=COLORS[i], edgecolor="white", linewidth=0.3)
            for bar, value in zip(bars, vals):
                ax.text(bar.get_x() + bar.get_width() / 2, value + 1.2, f"{value:.0f}", ha="center", va="bottom", fontsize=6)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=7.5)
        ax.set_ylabel("доля работ, %")
        ax.set_ylim(0, max(70, ax.get_ylim()[1]))
        ax.set_title(title, loc="left")
        ax.grid(axis="y", alpha=0.25, linewidth=0.5)
        ax.legend(fontsize=7, ncol=3, loc="upper right", framealpha=0.9)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    fig.suptitle("Методы по трём периодам: доля работ с упоминанием, %", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(os.path.join(FIG, "рис2_периоды_методы.jpg"), format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)


def fig_task_method():
    rows = read_csv("матрица_задача_метод.csv")
    methods = [key for key in rows[0].keys() if key not in ("задача", "n")]
    tasks = [f"{row['задача']} (n={row['n']})" for row in rows]
    matrix = np.array([[float(row[m]) for m in methods] for row in rows])
    # Ширина 6,1 дюйма = 15,5 см при вставке в статью; шрифты не масштабируются.
    fig, ax = plt.subplots(figsize=(6.1, 3.2))
    im = ax.imshow(matrix, cmap="YlOrRd", aspect="auto", vmin=0, vmax=max(45, matrix.max()))
    ax.set_xticks(range(len(methods)))
    ax.set_xticklabels(methods, rotation=90, ha="center", fontsize=7.0)
    ax.set_yticks(range(len(tasks)))
    ax.set_yticklabels(tasks, fontsize=7.0)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            if matrix[i, j] >= 3:
                ax.text(j, i, f"{matrix[i, j]:.0f}", ha="center", va="center", fontsize=6.6)
    ax.set_title("Задача × метод, 2010–2025: доля работ задачи с упоминанием метода, %", fontsize=7.8)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.ax.tick_params(labelsize=7.0)
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(FIG, "рис3_задача_метод_2010_2025.jpg"), format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)


def fig_data_method():
    rows = read_csv("матрица_данные_метод.csv")
    methods = [key for key in rows[0].keys() if key not in ("данные", "n")]
    sources = [f"{row['данные']} (n={row['n']})" for row in rows]
    matrix = np.array([[float(row[m]) if row[m] not in ("", None) else 0.0 for m in methods] for row in rows])
    # Ширина 6,1 дюйма = 15,5 см при вставке в статью; шрифты не масштабируются.
    fig, ax = plt.subplots(figsize=(6.1, 2.7))
    im = ax.imshow(matrix, cmap="YlGnBu", aspect="auto", vmin=0, vmax=max(65, matrix.max()))
    ax.set_xticks(range(len(methods)))
    ax.set_xticklabels(methods, rotation=90, ha="center", fontsize=7.0)
    ax.set_yticks(range(len(sources)))
    ax.set_yticklabels(sources, fontsize=7.0)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            if matrix[i, j] >= 3:
                ax.text(j, i, f"{matrix[i, j]:.0f}", ha="center", va="center", fontsize=6.6)
    ax.set_title("Данные × метод, 2010–2025: доля работ на данных с упоминанием метода, %", fontsize=7.8)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.ax.tick_params(labelsize=7.0)
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(FIG, "рис4_данные_метод_2010_2025.jpg"), format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)


def fig_countries():
    all_rows = read_csv("страны_2010_2025.csv")
    rows = all_rows[:12]
    labels = [row["страна"].replace("Соединенные", "Соединённые") for row in rows][::-1]
    values = [int(row["n"]) for row in rows][::-1]
    shares = [float(row["доля_%"]) for row in rows][::-1]
    fig, ax = plt.subplots(figsize=(6.4, 4.1))
    bars = ax.barh(labels, values, color="#4C72B0", edgecolor="white", linewidth=0.4)
    for bar, value, share in zip(bars, values, shares):
        ax.text(value + 6, bar.get_y() + bar.get_height() / 2, f"{value} ({share:.1f}%)", va="center", fontsize=7)
    ax.set_xlabel("число работ")
    n_total = sum(int(r["n"]) for r in all_rows)
    ax.set_title(f"Страны: первый автор/аффилиация, 2010–2025 (n = {n_total:,}".replace(",", " ") + ")", fontsize=9)
    ax.set_xlim(0, max(values) * 1.18)
    ax.grid(axis="x", alpha=0.25, linewidth=0.5)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "рис5_страны_2010_2025.jpg"), format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)


if __name__ == "__main__":
    fig_growth()
    fig_periods()
    fig_task_method()
    fig_data_method()
    fig_countries()
    print("Фигуры в", FIG)
