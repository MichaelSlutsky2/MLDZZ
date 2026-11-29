#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Пересчёт валидации автоматической классификации (центральные методы).

Протокол: эталон — объединение центральных меток двух кодировщиков,
метки «?» приведены к базовому семейству; текст для паттернов —
название + ключевые слова + первые 1000 знаков аннотации.
"""
import csv
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "данные", "методы_эволюция")
CORPUS = os.path.join(BASE, "данные", "openalex_статьи_лес_ML_2010_2025.csv")

FAMILIES = {
    "RF": r"\brandom\s*forests?\b",
    "SVM": r"\bsvm\b|support vector",
    "GBM/XGBoost": r"xgboost|\bxgb\b|lightgbm|catboost|gradient boost|boosted regression",
    "kNN": r"\bknn\b|k-nearest|nearest neighbo",
    "регрессии": r"logistic regression|linear regression|multiple linear regression|ridge regression|lasso",
    "ANN/MLP": r"\bann\b|\bmlp\b|artificial neural|multilayer perceptron|backpropagation|feedforward|bp neural",
    "CNN": r"(?<![\w-])cnn\b|convolutional neural",
    "U-Net": r"u-?net",
    "DeepLab": r"deeplab",
    "YOLO/R-CNN (детекция)": r"\byolo|faster r-?cnn|mask r-?cnn|\br-?cnn\b|rcnn",
    "LSTM/RNN": r"lstm|\brnn\b|recurrent neural|\bgru\b|gated recurrent|bilstm",
    "перенос обучения": r"transfer learning|fine-tun|fine-tuning",
    "трансформеры": r"transformer",
    "фунд. модели": r"foundation model|satmae|prithvi|alphaearth",
    "GAN": r"\bgan\b|generative adversarial",
    "PointNet": r"pointnet",
    "ансамбли": r"ensemble|stacking|blending|bagging",
}

LABEL_MAP = {
    "ANN_MLP": "ANN/MLP",
    "GBM_XGBoost": "GBM/XGBoost",
    "LSTM_RNN": "LSTM/RNN",
    "U_Net": "U-Net",
    "YOLO": "YOLO/R-CNN (детекция)",
    "перенос_обучения": "перенос обучения",
    "фунд_модели": "фунд. модели",
}


def read(name, delimiter=";"):
    with open(os.path.join(DATA, name), encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def normalize(label):
    label = label.strip().rstrip("?")
    return LABEL_MAP.get(label, label)


def labels(rows, column):
    return {
        int(row["n"]): {normalize(item) for item in (row[column] or "").split("|") if item.strip()}
        for row in rows
    }


def text_of(row):
    return " | ".join([
        row.get("title") or "",
        row.get("keywords") or "",
        (row.get("abstract") or "")[:1000],
    ]).lower()


def cohen_kappa(a, b):
    total = len(a) * len(FAMILIES)
    agree = 0
    expected = 0.0
    for fam in FAMILIES:
        both = sum(1 for n in a if fam in a[n] and fam in b[n])
        only_a = sum(1 for n in a if fam in a[n] and fam not in b[n])
        only_b = sum(1 for n in a if fam not in a[n] and fam in b[n])
        neither = sum(1 for n in a if fam not in a[n] and fam not in b[n])
        agree += both + neither
        p_a = (both + only_a) / len(a)
        p_b = (both + only_b) / len(a)
        expected += p_a * p_b + (1 - p_a) * (1 - p_b)
    po = agree / total
    pe = expected / len(FAMILIES)
    return po, pe, (po - pe) / (1 - pe)


def evaluate(subset_numbers, sample, reference):
    tp = fp = fn = 0
    per_family = {name: [0, 0, 0] for name in FAMILIES}
    examples = {}
    for row in sample:
        n = int(row["n"])
        if n not in subset_numbers:
            continue
        predicted = {name for name, pattern in FAMILIES.items() if re.search(pattern, text_of(row))}
        tp += len(predicted & reference[n])
        fp += len(predicted - reference[n])
        fn += len(reference[n] - predicted)
        for name in FAMILIES:
            hit_pred = name in predicted
            hit_ref = name in reference[n]
            if hit_pred and hit_ref:
                per_family[name][0] += 1
            elif hit_pred and not hit_ref:
                per_family[name][1] += 1
            elif not hit_pred and hit_ref:
                per_family[name][2] += 1
        for name in FAMILIES:
            hit_pred = name in predicted
            hit_ref = name in reference[n]
            if hit_pred != hit_ref:
                kind = "FP" if hit_pred else "FN"
                examples.setdefault(name, []).append((kind, n, row.get("title") or ""))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1, per_family, examples


def main():
    coder_a = read("кодировка_А.csv")
    coder_b = read("кодировка_Б.csv")
    sample = read("выборка_валидация2.csv")
    central_a = labels(coder_a, "центральные")
    central_b = labels(coder_b, "центральные")
    reference = {n: central_a[n] | central_b[n] for n in central_a}
    po, pe, kappa = cohen_kappa(central_a, central_b)
    print(f"Согласие: {po*100:.1f}% пар «работа × семейство»; каппа Коэна {kappa:.3f}")
    print("")

    corpus_rows = list(csv.DictReader(open(CORPUS, encoding="utf-8-sig")))
    year_by_title = {row["title"].strip().lower(): int(row["year"]) for row in corpus_rows}
    years = {int(row["n"]): year_by_title.get((row.get("title") or "").strip().lower(), 0) for row in sample}

    by_year = {}
    for n, year in years.items():
        by_year.setdefault(year, []).append(n)
    stratified = set()
    for year, numbers in by_year.items():
        stratified.update(sorted(numbers)[:12])
    enriched = set(years) - stratified

    all_numbers = set(years)
    for subset_name, subset in [(f"стратифицированная ({len(stratified)})", stratified), (f"обогащённая ({len(enriched)})", enriched), (f"вся ({len(all_numbers)})", all_numbers)]:
        precision, recall, f1, per_family, _ = evaluate(subset, sample, reference)
        print(f"{subset_name}: micro P = {precision:.3f}, R = {recall:.3f}, F1 = {f1:.3f}")
    print("")

    precision, recall, f1, per_family, examples = evaluate(all_numbers, sample, reference)
    for name, (a, b, c) in per_family.items():
        p = a / (a + b) if a + b else None
        r = a / (a + c) if a + c else None
        print(f"{name:18s} P={p:.2f}  R={r:.2f}  n_ref={a + c}" if p is not None and r is not None
              else f"{name:18s} P=n/a  R=n/a  n_ref={a + c}")

    with open(os.path.join(DATA, "примеры_ошибок.csv"), "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["семейство", "тип", "n", "название"])
        for name in sorted(examples):
            for kind, n, title in examples[name]:
                writer.writerow([name, kind, n, title])
    print("")
    print("Примеры ошибок: данные/методы_эволюция/примеры_ошибок.csv")


if __name__ == "__main__":
    main()
