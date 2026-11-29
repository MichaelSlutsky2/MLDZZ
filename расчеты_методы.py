#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Расчёты для статьи: эволюция методов ML в лесном ДЗЗ 2020-2025."""
import csv, math, re, os
from collections import Counter, OrderedDict
import numpy as np
from scipy.stats import chi2_contingency, fisher_exact

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, 'данные', 'openalex_статьи_лес_ML.csv')
OUT = os.path.join(BASE, 'данные', 'методы_эволюция')
FIG = os.path.join(BASE, 'фигуры_методы')
os.makedirs(OUT, exist_ok=True)
os.makedirs(FIG, exist_ok=True)

rows = list(csv.DictReader(open(SRC, encoding='utf-8-sig')))
rows = [r for r in rows if r['year'] in ('2020','2021','2022','2023','2024','2025')]
N = len(rows)
print(f'Поднабор 2020-2025: n = {N}')

FAMILIES = OrderedDict([
    ('RF', r'\brandom\s*forests?\b'),
    ('SVM', r'\bsvm\b|support vector'),
    ('GBM/XGBoost', r'xgboost|\bxgb\b|lightgbm|catboost|gradient boost|boosted regression'),
    ('kNN', r'\bknn\b|k-nearest|nearest neighbo'),
    ('регрессии', r'logistic regression|linear regression|multiple linear regression|ridge regression|lasso'),
    ('ANN/MLP', r'\bann\b|\bmlp\b|artificial neural|multilayer perceptron|backpropagation|feedforward|bp neural'),
    ('CNN', r'(?<![\w-])cnn\b|convolutional neural'),
    ('U-Net', r'u-?net'),
    ('DeepLab', r'deeplab'),
    ('YOLO/R-CNN (детекция)', r'\byolo|faster r-?cnn|mask r-?cnn|\br-?cnn\b|rcnn'),
    ('LSTM/RNN', r'lstm|\brnn\b|recurrent neural|\bgru\b|gated recurrent|bilstm'),
    ('перенос обучения', r'transfer learning|fine-tun|fine-tuning'),
    ('трансформеры', r'transformer'),
    ('фунд. модели', r'foundation model|satmae|prithvi|alphaearth'),
    ('GAN', r'\bgan\b|generative adversarial'),
    ('PointNet', r'pointnet'),
    ('ансамбли', r'ensemble|stacking|blending|bagging'),
])
CONTRAST = OrderedDict([
    ('CA-Markov/LCM', r'ca-?markov|cellular automata|\blcm\b|molusce|land change modeler'),
])

SUPER = OrderedDict([
    ('Классический ML', ['RF', 'SVM', 'GBM/XGBoost', 'kNN', 'регрессии']),
    ('Классические нейросети', ['ANN/MLP']),
    ('Глубокое обучение', ['CNN', 'U-Net', 'DeepLab', 'YOLO/R-CNN (детекция)', 'PointNet']),
    ('Трансформеры и перенос', ['трансформеры', 'фунд. модели', 'перенос обучения']),
    ('Ансамбли', ['ансамбли']),
])

COVER = r'forest cover|land cover|land use|lulc'
TASKS = OrderedDict([
    ('покров/землепользование', COVER),
    ('классификация/mapping', r'classification|mapping'),
    ('биомасса/углерод', r'biomass|carbon|\bagb\b|aboveground|carbon stock'),
    ('пожары', r'\bfire|burn|wildfire'),
    ('повреждения', r'disturbance|damage|pest|disease|windthrow|bark beetle|mortality|insect'),
    ('детекция крон', r'crown|individual tree|tree detection|tree counting|tree count'),
    ('видовой состав', r'species'),
    ('прогноз', r'forecast|future|projection|scenario|simulat'),
])

DATA_SRC = OrderedDict([
    ('Sentinel', r'sentinel'),
    ('Landsat', r'landsat'),
    ('SAR', r'\bsar\b|radar|sentinel-1|palsar|radarsat|\balos\b'),
    ('LiDAR', r'lidar|gedi|icesat|laser scanning|\bals\b'),
    ('БПЛА', r'uav|drone|unmanned aerial'),
    ('GEE', r'google earth engine'),
])

def full_text(r):
    return ((r.get('title') or '') + ' | ' + (r.get('keywords') or '') + ' | ' + (r.get('abstract') or '')).lower()

def title_text(r):
    return (r.get('title') or '').lower()

def hits(rows, pattern, field_fn=full_text):
    return [r for r in rows if re.search(pattern, field_fn(r))]

def wilson_ci(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z*z/n
    c = p + z*z/(2*n)
    m = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return ((c-m)/d, (c+m)/d)

def cochran_armitage(cases, totals, scores):
    p = sum(cases)/sum(totals)
    tbar = sum(s*t for s, t in zip(scores, totals))/sum(totals)
    num = sum(s*(k - t*p) for k, t, s in zip(cases, totals, scores))
    den = p*(1-p)*sum(t*(s-tbar)**2 for t, s in zip(totals, scores))
    if den == 0:
        return 0.0
    return num/math.sqrt(den)

def bh_fdr(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [pvals[order[i]]*m/(i+1) for i in range(m)]
    for i in range(m-2, -1, -1):
        q[i] = min(q[i], q[i+1])
    out = [0.0]*m
    for i, oi in enumerate(order):
        out[oi] = min(1.0, q[i])
    return out

years = ['2020','2021','2022','2023','2024','2025']
by_year = {y: [r for r in rows if r['year'] == y] for y in years}

# --- 1. годовые ряды: упоминание + title ---
def yearly_table(pattern, field_fn):
    res = {}
    for y in years:
        k = sum(1 for r in by_year[y] if re.search(pattern, field_fn(r)))
        res[y] = k
    return res

print('\n=== ГОДОВЫЕ РЯДЫ (упоминание), % с Wilson CI ===')
series = {}
with open(os.path.join(OUT, 'годовые_ряды_семейств.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['семейство','год','k','n','доля_%','ci_lo_%','ci_hi_%','счёт'])
    for name, pat in list(FAMILIES.items()) + list(CONTRAST.items()):
        yearly = yearly_table(pat, full_text)
        title_y = yearly_table(pat, title_text)
        series[name] = yearly
        print(f'\n{name}:')
        for y in years:
            n = len(by_year[y]); k = yearly[y]
            lo, hi = wilson_ci(k, n)
            tk = title_y[y]
            print(f'  {y}: {k}/{n} = {k/n*100:.1f}% [{lo*100:.1f};{hi*100:.1f}]  (title: {tk})')
            w.writerow([name, y, k, n, f'{k/n*100:.2f}', f'{lo*100:.2f}', f'{hi*100:.2f}', 'упоминание'])
            w.writerow([name, y, tk, n, f'{tk/n*100:.2f}', '', '', 'title'])

# --- 2. суперсемейства ---
print('\n=== СУПЕРСЕМЕЙСТВА ===')
super_series = {}
with open(os.path.join(OUT, 'годовые_ряды_семейств.csv'), 'a', newline='') as f:
    w = csv.writer(f)
    for sname, members in SUPER.items():
        pat = '(' + '|'.join('(?:%s)' % FAMILIES[m] for m in members) + ')'
        super_series[sname] = yearly_table(pat, full_text)
        print(f'\n{sname}:')
        for y in years:
            n = len(by_year[y]); k = super_series[sname][y]
            lo, hi = wilson_ci(k, n)
            print(f'  {y}: {k}/{n} = {k/n*100:.1f}% [{lo*100:.1f};{hi*100:.1f}]')
            w.writerow([sname, y, k, n, f'{k/n*100:.2f}', f'{lo*100:.2f}', f'{hi*100:.2f}', 'упоминание'])

# --- 3. тренды: Кохрана-Армитеджа + BH-FDR ---
print('\n=== ТРЕНДЫ (Кохрана-Армитедж, z; BH-FDR q) ===')
trend_rows = []
for name in list(FAMILIES.keys()) + list(SUPER.keys()) + list(CONTRAST.keys()):
    if name in FAMILIES:
        pat = FAMILIES[name]
    elif name in SUPER:
        pat = '(' + '|'.join('(?:%s)' % FAMILIES[m] for m in SUPER[name]) + ')'
    else:
        pat = CONTRAST[name]
    cases, totals, scores = [], [], list(range(len(years)))
    for y in years:
        k = sum(1 for r in by_year[y] if re.search(pat, full_text(r)))
        cases.append(k); totals.append(len(by_year[y]))
    z = cochran_armitage(cases, totals, scores)
    trend_rows.append((name, z))
    d2020 = cases[0]/totals[0]*100; d2025 = cases[-1]/totals[-1]*100
    print(f'{name:22s} z={z:+6.2f}  {d2020:5.1f}% -> {d2025:5.1f}%  (сдвиг {d2025-d2020:+5.1f} п.п.)')
pvals = [math.erfc(abs(z)/math.sqrt(2)) for _, z in trend_rows]
qs = bh_fdr(pvals)
print('\nBH-FDR q-values:')
for (name, z), p, q in zip(trend_rows, pvals, qs):
    print(f'{name:22s} p={p:.4f}  q={q:.4f}  {"*** значим" if q<0.05 else "н/з"}')

# --- 3b. z-тесты: 2022 vs остальные годы (Бонферрони 0.01) ---
print('\n=== z-ТЕСТЫ 2022 vs ОСТАЛЬНЫЕ ГОДЫ (Бонферрони 0.01) ===')
def two_prop_z(k1, n1, k2, n2):
    p1, p2 = k1/n1, k2/n2
    p = (k1 + k2)/(n1 + n2)
    se = math.sqrt(p*(1-p)*(1/n1 + 1/n2))
    return 0.0 if se == 0 else (p1 - p2)/se

series_2022 = {
    'CNN': FAMILIES['CNN'],
    'Глубокое обучение': '(' + '|'.join('(?:%s)' % FAMILIES[m] for m in SUPER['Глубокое обучение']) + ')',
}
for sname, pat in series_2022.items():
    k22 = sum(1 for r in by_year['2022'] if re.search(pat, full_text(r)))
    n22 = len(by_year['2022'])
    print(f'{sname}: 2022 = {k22}/{n22} = {k22/n22*100:.1f}%')
    for y in ['2020', '2021', '2023', '2024', '2025']:
        ky = sum(1 for r in by_year[y] if re.search(pat, full_text(r)))
        ny = len(by_year[y])
        z = two_prop_z(k22, n22, ky, ny)
        p = math.erfc(abs(z)/math.sqrt(2))
        print(f'  vs {y}: {ky}/{ny} = {ky/ny*100:.1f}%  z={z:+.2f}  p={p:.4f}')

# --- 4. матрицы задача x метод, данные x метод ---
print('\n=== МАТРИЦА ЗАДАЧА x МЕТОД (доля работ задачи с методом, %) ===')
task_method = {}
with open(os.path.join(OUT, 'матрица_задача_метод.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['задача','n_задачи'] + list(FAMILIES.keys()))
    for tname, tpat in TASKS.items():
        tro = hits(rows, tpat)
        if tname == 'классификация/mapping':
            tro = [r for r in tro if not re.search(COVER, full_text(r))]
        task_method[tname] = {'n': len(tro)}
        for mname, mpat in FAMILIES.items():
            k = sum(1 for r in tro if re.search(mpat, full_text(r)))
            task_method[tname][mname] = k/len(tro)*100 if tro else 0.0
        w.writerow([tname, len(tro)] + [f'{task_method[tname][m]:.1f}' for m in FAMILIES])
    for tname in TASKS:
        n = task_method[tname]['n']
        top = sorted(FAMILIES, key=lambda m: -task_method[tname][m])[:5]
        print(f'{tname} (n={n}): ' + ', '.join(f'{m} {task_method[tname][m]:.0f}%' for m in top))

print('\n=== МАТРИЦА ДАННЫЕ x МЕТОД ===')
with open(os.path.join(OUT, 'матрица_данные_метод.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['данные','n'] + list(FAMILIES.keys()))
    for dname, dpat in DATA_SRC.items():
        dro = hits(rows, dpat)
        row = [dname, len(dro)]
        for mname, mpat in FAMILIES.items():
            k = sum(1 for r in dro if re.search(mpat, full_text(r)))
            row.append(f'{k/len(dro)*100:.1f}' if dro else '')
        w.writerow(row)

# --- 5. страна x семейство (кем применяется) ---
print('\n=== СТРАНА x СУПЕРСЕМЕЙСТВО (первый автор, %) ===')
countries = Counter(r['first_country'] for r in rows if r['first_country'])
top_c = [c for c, _ in countries.most_common(9)]
with open(os.path.join(OUT, 'матрица_страна_семейство.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['страна','n'] + list(SUPER.keys()))
    for c in top_c:
        cro = [r for r in rows if r['first_country'] == c]
        row = [c, len(cro)]
        for sname, members in SUPER.items():
            pat = '(' + '|'.join('(?:%s)' % FAMILIES[m] for m in members) + ')'
            k = sum(1 for r in cro if re.search(pat, full_text(r)))
            row.append(f'{k/len(cro)*100:.0f}')
        w.writerow(row)
        print(f'{c} (n={len(cro)}): ' + ', '.join(f'{row[2+i]}%' for i in range(len(SUPER))))

# --- 6. title-счёт итого ---
print('\n=== ИТОГОВЫЙ TITLE-СЧЁТ vs УПОМИНАНИЕ ===')
for name, pat in FAMILIES.items():
    k_all = sum(1 for r in rows if re.search(pat, full_text(r)))
    k_tit = sum(1 for r in rows if re.search(pat, title_text(r)))
    print(f'{name:22s} упоминание {k_all:4d} ({k_all/N*100:4.1f}%)   title {k_tit:3d} ({k_tit/N*100:4.1f}%)   title/упом {k_tit/max(k_all,1)*100:4.0f}%')

print('\nГотово. CSVs в', OUT)
