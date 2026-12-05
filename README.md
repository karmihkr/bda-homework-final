# Big Data Analytics: прогноз будущих WARN/ERROR по телеметрии

**Карина Кротова · B24-CBS-01 · индивидуальная работа**

Итоговый университетский проект объединяет существующее исследование телеметрии
с версиями данных DVC, контейнерами Docker Compose, PostgreSQL, BI и GitHub Actions.
Бизнес-вопрос: можно ли по истории сетевых измерений заранее выделять узлы с будущими
предупреждениями? Цель модели — наличие `WARN/ERROR` в следующие 7 суток,
**не подтверждённая авария**. Все источники — синтетические учебные данные;
они не являются производственными данными Ростелекома.

Модели показали качество около случайного ранжирования. Главный результат проекта —
воспроизводимая аналитическая система и честная проверка гипотезы, а не готовность
модели к эксплуатации. Фактические статусы проверок: [протокол](docs/final_validation.md).

## Быстрый старт

Нужны Git, Docker Desktop с работающим daemon и Docker Compose v2+.
Команды выполняются из **корня Git checkout** `bda-homework-final`.

```bash
cp .env.example .env
docker compose up --build
```

После успешного завершения `pipeline` откройте **http://localhost:8501**.
По умолчанию запускается компактный `demo`, не требующий Google Drive и сырого набора.
Панель предупреждает о режиме демонстрации. Пакетный pipeline заканчивается с кодом 0;
база и BI продолжают работать. Первый build скачивает зависимости и может занять несколько минут.

```bash
# Повторное выполнение: те же ключи запуска, без дублей в БД
docker compose run --rm pipeline
# Безопасная остановка с сохранением данных PostgreSQL
docker compose down
```

`down -v` удаляет том с БД: для обычной остановки его применять не нужно.
Пароль в `.env.example` — публичный учебный default для локальной изолированной среды;
замените его в своей `.env` до запуска. Для URL подключения используйте URL-совместимый пароль
либо percent-encoding спецсимволов. PostgreSQL не публикуется на хост, BI слушает только loopback.

## Источники и выбор задачи

В локальном учебном комплекте есть CDR, обращения поддержки, словари и телеметрия.
В финальной модели используется **только телеметрия**: у неё есть исполняемый
конвейер `telemetry_failure_modeling.py`, сохранённые модели и воспроизводимая прокси-разметка.
У обращений нет проверенной связи с сетевыми узлами; искусственное объединение не выполняется.
Ранее завершённые задания в родительской папке и исторические результаты не изменяются.

Проверенный профиль полного исследования: 90 JSONL-файлов, **1 849 246 измерений**,
**45 000 узлов**, период 01.10–29.12.2025. Эти значения зафиксированы в
[исходной оценке](docs/reference/evaluation.json). Источники `raw` и `late_delivery`
обрабатываются по существующим правилам `telemetry_hw.py`; аудит сохраняется отдельно.
Отсутствие `ingest_ts` не позволяет подтвердить доступность поздних событий на момент прогноза.

| Набор | Назначение | Масштаб и ограничения |
|---|---|---|
| Полный | Исследование на имеющейся учебной телеметрии | 388 622 строки узел × cutoff, 29 колонок, 15 признаков |
| Demo | Быстрый Compose и CI | 120 узлов × 90 дней; 10 800 сгенерированных измерений → 1 080 строк признаков |

Demo — независимые псевдослучайные события с seed 42, а не уменьшенная выборка полного
эксперимента. Его метрики не подтверждают качество на полном наборе.

## Архитектура

Телеметрия → валидация → ETL/UTC → признаки за 7 суток → LR/XGBoost →
метрики и прогнозы → PostgreSQL → Streamlit. DVC версионирует полный Parquet.

![Архитектура проекта](architecture.png)

[Mermaid и контракты потоков](architecture.md). Сплошные стрелки — данные,
пунктир — версии, CI и инфраструктура. Google Drive на схеме помечен как требующий
авторизации; его работоспособность не подразумевается наличием конфигурации.

## Структура репозитория

```text
.
├── README.md, architecture.md, architecture.png
├── telemetry_hw.py                 # существующая загрузка и нормализация
├── telemetry_failure_modeling.py    # существующие признаки и модели
├── config.json                     # окна, срезы, признаки, seed и поиск
├── final_bda/
│   ├── features.py                 # подготовка и проверка полного набора / demo
│   ├── pipeline.py                 # модели → артефакты → база
│   ├── database.py                 # схема, транзакции, чтение для BI
│   └── dashboard.py                # Streamlit
├── data/                           # DVC metadata и manifest; Parquet игнорируется
├── .dvc/                           # конфигурация; cache/credentials игнорируются
├── Dockerfile, docker-compose.yml, .env.example
├── .github/workflows/ci.yml
├── requirements*.txt, constraints.txt, pytest.ini
├── tests/
├── scripts/                        # проверки Compose, схемы и презентации
├── docs/                           # протокол, публикация, исторические результаты
├── presentation/                   # PPTX, PDF и визуальные проверки
└── generator/                      # исходный учебный генератор
```

`dataset/`, `processed/`, `outputs/` и `.venv/` остаются локальными и не включаются в Git.
В [docs/previous](docs/previous/README.md) сохранён README предыдущего состояния;
там же исходные архитектура и Dockerfile. Исходные скрипты, тесты, модели и данные сохранены.

## Установка Python

Проверяемая версия — **Python 3.12**. На macOS для XGBoost нужен OpenMP: `brew install libomp`. В Docker библиотека libgomp1 устанавливается в образ. Для локального запуска без Docker:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m final_bda.pipeline --mode demo
python -m streamlit run final_bda/dashboard.py
```

Локальный запуск без `DATABASE_URL` использует `outputs/local.db` (SQLite) для удобства
проверки. В Compose используется PostgreSQL. Для своей PostgreSQL задайте
`DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DB` через окружение.
Файлы `.env` автоматически читает Compose; Python CLI сам по себе их не читает.

`requirements.txt` сохраняет зависимости прежнего исследования;
`requirements-app.txt` добавляет BI и PostgreSQL, `requirements-dev.txt` — DVC, тесты
и локальную сборку документов. `constraints.txt` фиксирует проверенные прямые зависимости.
Для Docker используются те же ограничения версий. Полный transitive lock между ОС
не заявляется; версии фактического модельного запуска также записываются в evaluation.json.

## Полный набор признаков

```bash
python -m final_bda.features --mode full --dataset dataset --output data/features.parquet
```

Команда читает настоящие локальные учебные JSONL, вызывает существующие
`load_data` и `build_dataset`, не подменяет источник demo. Нужен доступ к `dataset/`.
Источник можно получить у автора учебного набора либо заново сгенерировать исходным
генератором (это другая версия данных; метрики могут измениться):

```bash
python -m generator.tdg --level S --out ./dataset --seed 20260827 --clean
```

**Не запускайте генератор поверх своего существующего набора:** `--clean` очищает указанный
выходной каталог. Выберите отдельную новую папку и передайте её через `--dataset`.
Для уровня S требуется достаточно дискового пространства. Сырые данные не публикуются.

[Паспорт и схема признаков](docs/features.md), [машинный manifest](data/features.manifest.json).
Ключ строки — `row_id`; 15 признаков агрегируют нагрузку, задержку, ошибки, число измерений
и давность событий. Метка и диагностические будущие поля никогда не входят в X.
NaN отдельных числовых значений импутируются на train. Проверяются уникальность,
бинарная метка, оба класса, отсутствие бесконечностей и временные границы.

## DVC и Google Drive

Установлены/объявлены `dvc` и `dvc-gdrive`. Полный файл `data/features.parquet`
хранится через [data/features.parquet.dvc](data/features.parquet.dvc); сам Parquet исключён из Git.
Обычная команда учёта после изменения данных:

```bash
dvc add data/features.parquet
dvc status
```

**Важно:** обычный `dvc init` автоматически вызывает staging. Чтобы выполнить запрет
на staging, инициализация проведена через `dvc init --no-scm`, затем включена интеграция
с существующим Git (`dvc config core.no_scm false`) и задано `core.autostage=false`.
Повторная инициализация не нужна. Подробнее: [официальная документация DVC](https://doc.dvc.org/command-reference/init).

Настроен default remote `gdrive_storage` на реальный folder ID, предоставленный автором:
`gdrive://1h1w5W4gy8waP3CuPeROZO8TsFpby-WU8`.
Повторять настройку в этом checkout не нужно. Для нового проекта команды были бы:

```bash
dvc remote add -d gdrive_storage gdrive://1h1w5W4gy8waP3CuPeROZO8TsFpby-WU8
dvc config core.autostage false
```

Доступность GitHub не означает доступ к приватной папке Google Drive.
Для отправки и восстановления после личной авторизации:

```bash
dvc status
dvc push -r gdrive_storage
dvc pull -r gdrive_storage
```

Если dvc-gdrive потребует OAuth client ID/secret, создайте собственный OAuth desktop
client в Google Cloud, включите Google Drive API, добавьте себя как test user при
неопубликованном consent screen. На своём компьютере задайте секреты **только локально**:

```bash
dvc remote modify --local gdrive_storage gdrive_client_id 'ВАШ_OAUTH_CLIENT_ID'
dvc remote modify --local gdrive_storage gdrive_client_secret 'ВАШ_OAUTH_CLIENT_SECRET'
dvc push -r gdrive_storage
```

Затем откройте выданный DVC OAuth URL, войдите своим аккаунтом с доступом к папке
и завершите браузерный диалог. Установленная версия может потребовать собственный client:
[инструкция Google Drive remote](https://doc.dvc.org/user-guide/data-management/remote-storage/google-drive).
Не передавайте секреты в чат. `.dvc/config.local` и cache игнорируются.
`dvc status` проверяет локальный cache; для состояния облака используйте `dvc status -c`.

Безопасная проверка облачного восстановления, не удаляющая исходный файл:

```bash
python scripts/check_dvc_restore.py --remote
```

В текущем checkout путь OAuth credentials задан локально внутри игнорируемой `.dvc/tmp/`.
При ошибке запуска OAuth callback выполняйте `dvc push` из обычного локального терминала:
нужен браузер и свободный localhost:8080 либо 8090. Авторизация в sandbox не завершалась.

Скрипт копирует только DVC metadata/config во временную папку, использует отдельный cache,
вызывает pull и сверяет SHA-256. Передайте `--remote` после успешного личного `dvc push`.
Без флага проверяется восстановление из локального cache — это отдельная проверка,
которая не доказывает работу Google Drive. Статусы указаны в [протоколе](docs/final_validation.md).

## Docker Compose

| Сервис | Работа | Готовность и хранение |
|---|---|---|
| `pipeline` | Валидация, признаки, LR + baseline/tuned XGBoost, прогнозы, запись в БД | Ждёт healthy db и повторно проверяет соединение; batch exit 0 |
| `db` | PostgreSQL 16, таблицы runs/model_metrics/predictions | pg_isready, persistent volume postgres_data |
| `bi` | Streamlit, сравнение моделей, матрица ошибок и прогнозы | Читает БД, pool_pre_ping и повтор каждые 10 секунд |

Запуск и остановка: `docker compose up --build`, `docker compose down`.
Схема создаётся pipeline. Транзакционная перезапись одного run_id и составные primary key
предотвращают дубли. PostgreSQL advisory lock защищает повторные конкурентные записи.
`run_id` включает данные, код, конфигурацию и версии; другой эксперимент хранится отдельно.

Полный режим после DVC pull или генерации признаков:

```bash
PIPELINE_MODE=full SEARCH_COUNT=2 docker compose up --build
```

Либо задайте эти параметры в `.env`. Значение 2 воспроизводит объём поиска исторического
расчёта; стандартный исследовательский `config.json` задаёт 16 кандидатов.
При `SEARCH_COUNT=16` это новый эксперимент; не приписывайте ему исторические метрики.
`data/` монтируется read-only, новые артефакты пишутся в `outputs/full/`.
Исходный полный исследовательский запуск с SHAP также сохранён:

```bash
python telemetry_failure_modeling.py --dataset dataset --output outputs/research --search-count 16
```

BI доступен на **http://localhost:8501**; `BI_PORT` меняет порт хоста.
Для реальной проверки всего стека после запуска Docker:

```bash
docker compose config --quiet
python scripts/check_compose.py
docker compose down
```

Проверочный скрипт рассчитан на свежую demo-БД (один запуск).
В существующем томе с другими экспериментами используйте отдельное Compose-окружение;
не удаляйте рабочий том ради теста. Например, при свободном порте 8501:

```bash
COMPOSE_PROJECT_NAME=bda-final-check python scripts/check_compose.py
COMPOSE_PROJECT_NAME=bda-final-check docker compose down
```

Для проверки также полного DVC-набора добавьте `--full` к запуску скрипта.
В штатном CI выполняется только demo, без доступа к полным данным.

**Фактически проверено локально:** образ собран; PostgreSQL и BI healthy; pipeline exit 0;
demo и полный режим записали реальные результаты в PostgreSQL. Повторные запуски не
увеличили counts. BI восстановил чтение после временного отключения БД. После down/up
без pipeline данные сохранились: 2 эксперимента, 6 строк метрик, 85 221 прогноз.
Контейнеры в конце проверки остановлены, постоянный volume сохранён.
[Runtime-протокол](docs/compose_validation.json), [проверка восстановления BI](docs/bi_recovery.json),
[проверка volume](docs/persistence_validation.json).
В подготовленном локальном томе можно выбрать `full` в панели для полных метрик;
в новом checkout до полного запуска доступен только demo.

## CI/CD

[Workflow](.github/workflows/ci.yml) запускается **на каждый push**, дополнительно на pull request:
checkout → Python 3.12 → зависимости → pytest → Compose config → Docker build →
три demo-сервиса → проверка БД/BI/повтора → логи и остановка.
Образ никуда не публикуется. Google Drive, OAuth, полный набор и GPU не нужны.
Используются `actions/checkout@v6` и `actions/setup-python@v6`, опубликованные
в [официальных репозиториях](https://github.com/actions/checkout) [GitHub Actions](https://github.com/actions/setup-python).

Проверить размещённые запуски после личного push:
**https://github.com/karmihkr/bda-homework-final/actions**.
До публикации успех hosted CI не заявляется и зелёный badge не отображается.

## Результаты и интерпретация

Ниже — **сохранённый полный эксперимент от 22.11.2026**, поиск по двум кандидатам,
не новый 16-кандидатный расчёт. Источник: [evaluation.json](docs/reference/evaluation.json).

| Модель | ROC-AUC на test | AP на test |
|---|---:|---:|
| Logistic Regression | 0,501920 | 0,024206 |
| XGBoost baseline | 0,489984 | 0,023911 |
| XGBoost tuned | 0,490521 | 0,023887 |

Train: 215 388 строк; validation: 88 253; test: **84 981**, из них 2 068 положительных
(2,4335%). AP сопоставим с частотой класса; полезный сигнал не выявлен.
Высокая accuracy на редком классе сама по себе не доказывает качество.

| XGBoost tuned: порог с validation 0,02890045 | Test |
|---|---:|
| TP / FP / TN / FN | 89 / 3 730 / 79 183 / 1 979 |
| Precision / Recall | 2,3305% / 4,3037% |
| Тревог на 1000 прогнозов | 44,9395 |

Бюджет 20/1000 применялся при выборе порога на validation, на test он не соблюдается.
Модель не рекомендована для эксплуатационных решений. Слабый результат не скрывается
другим порогом или красивым интерфейсом. Текущие воспроизводимые локальные прогоны
и их сравнение с историей описаны в протоколе; demo всегда отделён.

Повторный полный расчёт в текущем macOS-окружении (05.12.2026), те же данные и два
кандидата поиска, дал следующие **новые**, отдельно сохранённые результаты:

| Модель | ROC-AUC на test | AP на test |
|---|---:|---:|
| Logistic Regression | 0,501920 | 0,024206 |
| XGBoost baseline | 0,485164 | 0,023669 |
| XGBoost tuned | 0,485072 | 0,023564 |

Источник: [docs/local_runs.json](docs/local_runs.json), включая платформу, версии,
SHA-256 и счётчики до/после повторной записи. На текущей платформе validation выбрал
второго кандидата; исторический Linux-расчёт — первого. Причина расхождения обучения
XGBoost между платформами отдельно не установлена. Вывод о слабом качестве одинаков;
старые результаты не заменяются новыми. Новый полный Linux-расчёт в Docker Compose
воспроизвёл исторические ROC-AUC/AP всех трёх моделей в точности
([проверка](docs/compose_validation.json)). Загрузка **исторических** моделей воспроизвела
их scores с max abs difference ≤ 6×10⁻⁸: [проверка артефактов](docs/reference/artifact_verification.json).

## Артефакты

- [DVC metadata](data/features.parquet.dvc), [схема и происхождение](data/features.manifest.json).
- [Compose](docker-compose.yml), [Dockerfile](Dockerfile), [CI](.github/workflows/ci.yml).
- [Архитектура Mermaid](architecture.md), [PNG](architecture.png).
- [Защита: 6 слайдов PPTX](presentation/BDA_Final_Defense.pptx), [PDF](presentation/BDA_Final_Defense.pdf).
- [Протокол проверок](docs/final_validation.md), [инструкция личной публикации](docs/manual_publish.md).
- [Точный перечень изменений](docs/change_inventory.md), [проверка публикационной безопасности](docs/security_review.json).
- [Историческая оценка](docs/reference/evaluation.json), [порог](docs/reference/selection_frozen.json),
  [отчёт предыдущего рефакторинга](refactoring_report.md).

Подлинный редактируемый шаблон РТК ИТ в проекте не найден. Презентация использует
собственный аккуратный корпоративный стиль без заявления об официальном шаблоне и без логотипов.

## Воспроизводимость

Seed 42; фиксированные временные срезы из config.json; история строго до cutoff.
Подбор preprocessing только на train, параметров и порога — только на validation.
SHA-256 источников, признаков и кода записываются в manifest. Исходный конвейер сохраняет
joblib/UBJ и SHAP, финальный — отдельные joblib/UBJ, evaluation.json и predictions.parquet.
Загружайте joblib только из доверенных источников. Результаты могут немного отличаться
между ОС/версиями библиотек; это отражается в run_id и metadata.

Автотесты проверяют детерминизм, временные границы и отсутствие использования будущих
значений в X, схему, артефакты моделей, повторную запись, чтение BI и конфигурацию CI.
Локальные SQLite-проверки дополнены фактическими проверками PostgreSQL в Compose,
повторных записей, восстановления BI и постоянного volume.
Презентация пересобирается `python scripts/build_presentation.py`, визуальные страницы —
`python scripts/render_slides.py`; схема —
`python scripts/render_architecture.py` при наличии Mermaid CLI 12.2.0, Node.js и Chrome.

## Ограничения и развитие

- Синтетическая выборка и прокси-цель не доказывают экономическую пользу на реальной сети.
- Нет независимого журнала аварий и ingest_ts; возможна ошибка доступности поздних событий.
- На test есть 4 285 строк без будущих измерений: отсутствие WARN/ERROR при неполной наблюдаемости не доказывает исправность узла.
- Узлы повторяются между временными срезами: это оценка будущих периодов, не обобщение на новые узлы.
- Нет проверки устойчивости на нескольких независимых временных периодах.
- Для следующего этапа нужны реальная разметка, контроль дрейфа, анализ калибровки и стоимости FP/FN.
- Личный Google OAuth и hosted CI ещё требуют действий автора. Docker runtime уже проверен локально.

## Решение проблем

| Проблема | Действия |
|---|---|
| Docker daemon unavailable | Откройте Docker Desktop, дождитесь запуска engine, выполните `docker info`, затем `docker compose up --build` |
| Порт 8501 занят | Укажите `BI_PORT=8502` в `.env` и откройте localhost:8502 |
| Ошибка подключения PostgreSQL | `docker compose ps --all`, `docker compose logs db pipeline`; проверьте healthcheck и параметры `.env`. В контейнерах hostname — db |
| Пароль изменён, а том старый | Инициализационные POSTGRES_* действуют только на пустой volume. Верните исходные параметры или измените пароль в БД, не удаляя данные |
| Нет DVC Parquet | Выполните `dvc pull` после настройки доступа либо пересчитайте из своего dataset; для быстрого старта оставьте demo |
| Ошибка Google OAuth | Проверьте Drive API, consent screen/test user и собственный desktop client; секреты задавайте с `--local` |
| Ошибка libxgboost / libomp на macOS | Установите `brew install libomp`, затем повторите запуск из venv |
| Нет Python-зависимостей | Активируйте Python 3.12 venv и установите `pip install -r requirements-dev.txt` |
| pytest упал | Выполните `python -m pytest -q -x`, проверьте версию Python/venv и полный traceback; не подменяйте результаты PASS |
| BI ещё не видит таблицы | Дождитесь exit 0 pipeline, проверьте его логи; BI повторит чтение через 10 секунд |

## Публикация и сдача

Все изменения подготовлены **локально, без staging, commit и push**.
Автор лично проверяет и публикует проект по [пошаговой инструкции](docs/manual_publish.md).
Единственная ссылка для сдачи: **https://github.com/karmihkr/bda-homework-final**.


## Проверка гипотез улучшения модели — 05.12.2026

[Подробный отчёт](docs/model_improvement_report.md) содержит воспроизведённый baseline, 10 новых конфигураций, 50 past-only признаков, отдельные горизонты WARN/ERROR, операционные бюджеты и ограничения временного holdout. Новые признаки не помогли; выбранный по validation кандидат LR не даёт убедительного преимущества над уже имевшейся LR и увеличивает ложные тревоги относительно tuned XGBoost. Основной pipeline и DVC Parquet сохранены.

Протокол/параметры/результаты: [docs/model_improvement/](docs/model_improvement/). Новые модели и реальные validation/test-score: [artifacts/model_improvement_v1/](artifacts/model_improvement_v1/). Результаты не следует называть оценкой на новом независимом test: после старого периода доступны только шесть будущих суток.

```bash
.venv/bin/python -m final_bda.model_improvement --run-id model_improvement_v1_repeat
.venv/bin/python scripts/check_model_improvement.py
.venv/bin/python scripts/check_model_reproduction.py --run-id model_reproduction_20261205
.venv/bin/python -m pytest -q
```

Повторный run-id создаёт отдельные результаты. В `model_reproduction_20261205` повторно обучены все 10 конфигураций: validation-метрики и реальные score совпали точно (max difference 0.0). Это проверка воспроизводимости, а не новый независимый test. Нужны исходные JSONL и исходный DVC Parquet. Основной pipeline запускается прежними командами; новая модель в него не внедрялась. Дополнительный dvc push не требуется: исходные данные и .dvc metadata не изменялись. Облачная публикация не выполнялась.

Презентация сохраняет шесть слайдов; повторяющаяся авторская подпись удалена, имя и группа показаны только на титуле. Слайд 4 сравнивает исходный XGBoost и нового кандидата с фактическими ограничениями. Генератор по умолчанию создаёт PPTX и PDF общего макета; --export-powerpoint требует работающей автоматизации Office. В текущей проверке она отказала также на подлинном шаблоне, поэтому итоговый PDF сформирован ReportLab, а нативный экспорт отмечен BLOCKED.


## Дополнительный эксперимент: синтетическая телеметрия v2

Version B — отдельный имитационный сценарий деградации и стохастических инцидентов. Цель: onset симулированного инцидента за следующие7 суток. Исходный WARN/ERROR benchmark и его почти случайные результаты сохранены; AUC v2 не является улучшением на прежних данных.

Выбранные только по validation модели, seed71201/71202/71203: test ROC-AUC0.764618/0.734514/0.780178, AP0.197286/0.203283/0.223457. Все3 выбора и пороги сохранены до раскрытия test. Повторные32 label-shuffle контроля на seed дают средние AUC0.480141/0.482262/0.500055. Это диагностика внутри симуляции, не доказательство production-применимости. Полный поиск не повторялся.

[Исследование](docs/telemetry_v2/final_report.md), [отрицательные контроли](docs/telemetry_v2/negative_control_report.md), [валидация](docs/telemetry_v2/validation.md), [конфигурация](experiments/telemetry_v2/config.json).

Канонический набор: `data/telemetry_v2/canonical/`, около69.53MB: telemetry, incidents и features для трёх seed плюс конфигурация и SHA-256 manifest. Отдельный DVC target: `data/telemetry_v2/canonical.dvc`. Исходный `data/features.parquet.dvc` не изменялся. Кэш проверен изолированным восстановлением; новая облачная загрузка ожидает автора.

```bash
# Автор: загрузка новой версии в существующий remote (агент push НЕ выполнял)
dvc push data/telemetry_v2/canonical.dvc
# После авторского push: восстановление на другой машине
dvc pull data/telemetry_v2/canonical.dvc
```

Сохранённые модели и прогнозы находятся в `artifacts/telemetry_v2/`. До авторского push новый pull из Google Drive не гарантирован. OAuth-секреты в репозиторий не добавлялись.

Обычный `docker compose up --build` сохраняет исходные db/pipeline/bi. Для optional v2:

```bash
docker compose -f docker-compose.yml -f docker-compose.v2.yml --profile v2 up --build -d
# Повтор только inference v2 без переобучения:
docker compose -f docker-compose.yml -f docker-compose.v2.yml --profile v2 run --rm --no-deps v2
```

Откройте http://localhost:8501 и выберите запуск `telemetry_v2` в списке «Запуск». Внутри показаны версия, seed, отдельная цель, AUC/AP, prevalence, операционные метрики, распределение всех test-score и сравнение трёх seed. Выбор `demo`/`full` возвращает исходный benchmark. Для другого порта задайте `BI_PORT=8502` перед Compose-командой. Результаты пишутся под отдельными run_id, повтор не создаёт дублей; схема исходной БД не меняется.

Локальные проверки и отдельное воспроизведение данных:

```bash
python -m final_bda.pipeline_v2 --url sqlite:///outputs/v2_local.db
python -m experiments.telemetry_v2.demo --seed 71201
python -m pytest -q
# Выберите НЕСУЩЕСТВУЮЩИЙ каталог; команда не обучает модели:
python -m experiments.telemetry_v2.reproduce_data --seed 71201 --output /tmp/telemetry-v2-reproduction-71201
```

`reproduce_data` генерирует тот же seed и сверяет значения/dtypes с canonical при его наличии. `run.py` содержит первоначальный поиск и защищает завершённые results.json от перезаписи; повторный поиск для demo не нужен. Исторический `verify.py` проверяет первоначальный локальный outputs и дополнительно делает старые null-рефиты; текущий inference использует canonical и не требует outputs. Интеграционные тесты заново строят features из canonical telemetry/incidents.

Ограничения: симулятор не откалиброван по реальной сети; три seed и8 test-cutoff ограничивают внешнюю устойчивость. Row-shuffle контроль при зависимых узлах/датах не является строгим независимым permutation-тестом. Межплатформенные различия вероятностей отслеживаются: float64 atol1e-12, float32 дополнительно rtol4eps; все AUC/AP и операционные метрики должны совпадать точно. Реального production deployment нет.
