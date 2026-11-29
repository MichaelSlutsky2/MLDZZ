# Запросы, фильтры и регулярные выражения

## OpenAlex Works API

Запросы выполнялись в формате:

```
https://api.openalex.org/works?filter=from_publication_date:2010-01-01,to_publication_date:2026-12-31,type:article|review,title_and_abstract.search:<query>&per-page=200&page=<n>&select=<fields>&mailto=<email>
```

API `select`: `id, doi, title, publication_year, publication_date, type, language, primary_location, authorships, cited_by_count, abstract_inverted_index, primary_topic, keywords, open_access`. После обработки сохранялись: `id, doi, title, year, type, language, abstract, keywords, topic, country_codes, first_country`. Выгрузка: 20.10.2026.

## Девять запросов

1. `forest_ml`: `("remote sensing" OR "earth observation" OR satellite) AND ("machine learning" OR "deep learning" OR "artificial intelligence") AND (forest OR deforestation OR "forest cover")` — до дедупликации 723, после 722.
2. `forest_carbon_ml`: `(forest OR biomass) AND carbon AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning")`
3. `land_cover_ml`: `("land cover" OR "land use") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning")` — до дедупликации 464, после 462.
4. `rs_foundation`: `("remote sensing" OR "earth observation") AND ("foundation model" OR transformer OR "self-supervised")`
5. `russian_forest_rs`: `(forest OR "forest cover" OR "land cover") AND ("remote sensing" OR satellite) AND (Russia OR Russian OR Siberia OR "Russian Federation")` — до дедупликации 422, после 421.
6. `africa_forest_ml`: `(forest OR deforestation OR "forest cover") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning") AND (Africa OR Kenya OR Ethiopia OR Nigeria OR Ghana OR Tanzania OR Uganda OR Cameroon OR "South Africa" OR Morocco OR Senegal OR "Côte d'Ivoire" OR Zambia OR Zimbabwe OR Mozambique OR Madagascar)`
7. `latin_america_forest_ml`: `(forest OR deforestation OR "forest cover") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning") AND (Brazil OR Amazon OR Colombia OR Peru OR Mexico OR Chile OR Argentina OR Ecuador OR Bolivia OR Venezuela OR "Latin America")`
8. `central_asia_forest_ml`: `(forest OR deforestation OR "forest cover") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning") AND (Kazakhstan OR Uzbekistan OR Kyrgyzstan OR Tajikistan OR Turkmenistan OR "Central Asia")`
9. `russian_language_forest_rs`: `(forest OR "forest cover" OR deforestation OR "land cover") AND ("remote sensing" OR satellite)` с фильтром `language:ru`

## Фильтр лесного ML-поднабора

- Лесные термины: `forest, forests, deforestation, afforestation, reforestation, woodland, tree cover, mangrove, silviculture, boreal forest, tropical forest, forest cover, forest inventory, forest fire, forest canopy, forest biomass`; слово `forest` внутри `random forest` и `random forests` не считается лесным термином — перед проверкой вырезается шаблоном `\brandom\s+forests?\b`.
- ML-термины: `machine learning, deep learning, random forest, neural network, support vector, xgboost, convolutional, cnn, u-net, transformer, artificial intelligence, classifier, gradient boosting, lstm, foundation model, regression tree`.
- Если лесной термин есть в названии — работа включается. Иначе требуется ≥ 3 вхождения лесных терминов в названии/аннотации/ключевых словах и отсутствие исключающего термина в названии.
- После проверки названий дополнительно исключены 5 нелесных работ с дефисным `random-forest` и 7 дублей по названию; итоговый корпус — 1 808 работ (32 / 149 / 1 627 по периодам).
- Исключающие термины в названии: `crop, cropland, agricultur, irrigat, urban, soil salin, saline, electron content, green space, banana, yield, PM2, NO2, biodiversity, species distribution, land surface temperature, black carbon, mortality burden, wheat, fertiliz, nitrogen, plant traits, wildland fire`.

## Семейства методов (Python re, без учёта регистра)

- RF: `\brandom\s*forests?\b` (учитывает слитные написания `randomforest`; дефисные `random-forest` — нет)
- SVM: `\bsvm\b|support vector`
- GBM/XGBoost: `xgboost|\bxgb\b|lightgbm|catboost|gradient boost|boosted regression`
- kNN: `\bknn\b|k-nearest|nearest neighbo`
- Регрессии: `logistic regression|linear regression|multiple linear regression|ridge regression|lasso`
- ANN/MLP: `\bann\b|\bmlp\b|artificial neural|multilayer perceptron|backpropagation|feedforward|bp neural`
- CNN: `(?<![\w-])cnn\b|convolutional neural`
- U-Net: `u-?net`
- DeepLab: `deeplab`
- YOLO/R-CNN (детекция): `\byolo|faster r-?cnn|mask r-?cnn|\br-?cnn\b|rcnn`
- LSTM/RNN: `lstm|\brnn\b|recurrent neural|\bgru\b|gated recurrent|bilstm`
- Перенос обучения (строгий): `transfer learning|fine-tun|fine-tuning`
- Трансформеры: `transformer`
- Фундаментальные модели (строгий): `foundation model|satmae|prithvi|alphaearth`
- GAN: `\bgan\b|generative adversarial`
- PointNet: `pointnet`
- Ансамбли: `ensemble|stacking|blending|bagging`
- Клеточные автоматы: `ca-?markov|cellular automata|\blcm\b|molusce|land change modeler`

## Задачи и данные

- Задачи: покров/землепользование `forest cover|land cover|land use|lulc`; классификация/mapping (без работ о покрове) `classification|mapping`; биомасса/углерод `biomass|carbon|\bagb\b|aboveground|carbon stock`; пожары `\bfire|burn|wildfire`; повреждения `disturbance|damage|pest|disease|windthrow|bark beetle|mortality|insect`; детекция крон `crown|individual tree|tree detection|tree counting|tree count`; видовой состав `species`; прогноз `forecast|future|projection|scenario|simulat`.
- Тематические блоки: углерод/биомасса `carbon|biomass`; прогноз/сценарии `forecast|projection|scenario|ca-ann|lcm|molusce|cnn-lstm`; валидация/неопределённость `validation|accuracy|uncertainty|conformal`; временные ряды `time series|temporal|multi-temporal|landsat archive`; самоконтролируемое обучение `self-supervised`.
- Данные: Sentinel (Sentinel-1 и Sentinel-2) `sentinel`; Landsat `landsat`; SAR `\bsar\b|radar|sentinel-1|palsar|radarsat|\balos\b`; LiDAR `lidar|gedi|icesat|laser scanning|\bals\b`; БПЛА `uav|drone|unmanned aerial`; GEE `google earth engine|\bgee\b` — платформа обработки, а не сенсор. Для строки «SAR/LiDAR» в табл. 2 используется объединённый паттерн `lidar|\bsar\b|sentinel-1|radar|gedi|biomass mission`.
