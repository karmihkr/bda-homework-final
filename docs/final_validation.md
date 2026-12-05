# Протокол итоговой проверки

## Повторный аудит текущего рабочего дерева — 05.12.2026

До начала этого запуска уже присутствовали незакоммиченные код, результаты эксперимента и презентация. Они сохранены. Эксперимент полностью повторён с отдельным run-id `model_reproduction_20261205`, исходные результаты не перезаписаны. Эта таблица уточняет статус текущего запуска; ниже сохранён прежний подробный протокол.

| Проверка | Статус и фактическое подтверждение |
|---|---|
| pytest | PASS: 17 passed, 37 warnings in 3.08s |
| all_ten_candidates_retrained | PASS: exact validation scores and selection reproduced |
| all_predictions_metrics_thresholds | PASS: scripts/check_model_improvement.py + check_model_reproduction.py |
| strict_temporal_feature_contract | PASS: schema and future-mutation tests |
| full_linux_baseline | PASS: metrics exactly reproduce reference at matching thresholds |
| independent_future_holdout | BLOCKED: only six days; historical test already inspected |
| ERROR_models | BLOCKED: no positive labels in chronological splits |
| main_pipeline_promotion | NOT RUN: criteria not met |
| docker_build_demo_full_repeat_database_dashboard | PASS: 2 runs / 6 metrics / 85221 predictions; HTTP 200 |
| DVC_local_restore | PASS: original SHA-256 restored from local cache |
| DVC_cloud_push_pull | NOT RUN: no publication; no data change |
| PPTX_PDF_PNG_overview | PASS: 6 slides / 6 pages / 6 PNG / 6 overview tiles |
| footer_and_generator_rebuild | PASS: slide XML, masters, layouts and PDF; title author/group retained |
| visual_overflow | PASS: all six PNG and overview inspected; geometric checks passed |
| slide4_evidence | PASS: numeric claims match real predictions |
| native_Office_export | NOT RUN in current audit; previous attempt BLOCKED, PDF uses ReportLab common layout |
| hosted_CI | NOT RUN |
| Git_index | PASS: byte-identical SHA-256 to beginning of current audit |
| Git_operations | NOT RUN: no add, commit, push or PR |
| secrets_scan | PASS: new/modified text files and PPTX XML token scan; rendered images inspected |

Доказательства: [current_audit.json](model_improvement/current_audit.json), [reproduction_verification.json](model_improvement/reproduction_verification.json), [current_compose_verification.json](model_improvement/current_compose_verification.json). Изолированный тестовый Compose остановлен, его volume сохранён; исходные volumes не изменялись. Новая DVC-публикация не требуется.


Дата: **05.12.2026**. Проект индивидуальный: Карина Кротова, B24-CBS-01.
Рабочий Git checkout — вложенный `big_data_hw/bda-homework-final`, ветка `main`,
origin `https://github.com/karmihkr/bda-homework-final.git`.

PASS означает фактически выполненную проверку. BLOCKED — внешнее ограничение.
NOT RUN — проверка не выполнялась. Неуспешные промежуточные проверки исправлены
и повторены там, где это возможно. Необходимость личной авторизации не подменяется PASS.

| Проверка | Статус | Подтверждение | Оставшееся действие |
|---|---|---|---|
| Выбор и сохранение аналитики | PASS | Переиспользованы telemetry_hw и telemetry_failure_modeling; исходные скрипты, config, тесты и processed не менялись | Нет |
| Генерация полного Parquet | PASS | Реальные учебные JSONL → 388 622 × 29, 15 признаков; assert_frame_equal с историческим Parquet | Сохранить доступ к исходному набору |
| Валидация признаков | PASS | Уникальность, типы, классы, согласованность метки и временных границ; tests/test_final_bda.py | Нет |
| Загрузка исторических моделей | PASS | Три joblib загружены; max abs разница test-scores ≤ 5,961×10⁻⁸; reference/artifact_verification.json | Нет |
| DVC инициализация | PASS | .dvc/config, .dvcignore; core.no_scm=false, core.autostage=false; Git index пуст | Не повторять init |
| DVC add | PASS | data/features.parquet.dvc: MD5 3339ab51ff0fdbc7bd669713991a498b, 30 804 561 байт | Metadata добавить в Git лично |
| dvc status | PASS | «Data and pipelines are up to date.» | Нет |
| Google Drive remote | PASS | Default gdrive_storage настроен; доступность авторизации в текущем запуске не проверена | Сетевая проверка отдельно |
| dvc push в Google Drive | NOT RUN | Облачная публикация в текущем запуске не выполнялась; исходные DVC-данные неизменны | Новый push не требуется |
| dvc pull из Google Drive | NOT RUN | Проверено восстановление только из локального cache; сетевой pull не выполнялся | Не заявляется успех Google Drive |
| Изолированное восстановление из локального cache | PASS | scripts/check_dvc_restore.py, отдельная временная папка/cache, SHA-256 совпал; оригинал сохранён | Это не проверка Google Drive |
| docker compose config --quiet | PASS | Exit 0; три сервиса, volume, healthcheck, depends_on service_healthy | Нет |
| Docker image build | PASS | docker compose up --build -d успешно собрал bda-final:local; image_id в persistence_validation.json | Нет |
| docker compose up --build -d | PASS | Стек реально запущен; db и bi healthy, pipeline Exited (0); compose_validation.json | Нет |
| PostgreSQL healthy и записи в работающей PostgreSQL | PASS | PostgreSQL 16: demo 1/3/240, после full 2/6/85 221 (runs/metrics/predictions); повтор без изменения counts | Нет |
| Схема PostgreSQL | PASS | DDL, PK/FK проверены pytest; схема реально создана и использована в PostgreSQL | Нет |
| Pipeline demo | PASS | 10 800 измерений → 1 080 строк; 240 test-прогнозов, реальные метрики и joblib/UBJ | Нет |
| Pipeline full | PASS | 388 622 строки → 84 981 test-прогнозов; проверены SQLite и реальный PostgreSQL Compose | Нет |
| Идемпотентность записи demo | PASS | До/после: runs=1, model_metrics=3, predictions=240; run_id одинаков | Нет |
| Идемпотентность записи full | PASS | До/после: runs=1, model_metrics=3, predictions=84 981; run_id одинаков | Нет |
| BI import и отображение | PASS | Streamlit AppTest читает сохранённые записи; 3 KPI, сравнение моделей, матрица и прогнозы | Нет |
| Реальный локальный BI | PASS | Headless Chrome открыл Streamlit; docs/dashboard_demo.png, данные verified-demo.db | Screenshot относится к SQLite/demo |
| BI в Compose и чтение PostgreSQL | PASS | Health HTTP 200; read_dashboard читает модели/прогнозы; dashboard_compose.png — полный набор в PostgreSQL | Нет |
| BI после временного отключения БД | PASS | Живой браузер показал сообщение о недоступности; после start db чтение восстановилось без перезапуска BI; bi_recovery.json | Нет |
| Постоянный volume PostgreSQL | PASS | down → up db/bi без pipeline: counts не изменились; persistence_validation.json | Нет |
| docker compose down | PASS | Сервисы остановлены; повторный up db/bi без pipeline сохранил 2/6/85 221; затем финальный down | Volume сохранён |
| pytest | PASS | **17 passed, 37 warnings in 3.08s** | Добавлены 4 проверки experimental features / порогов / ёмкости; предупреждения Pandas/NumPy и Streamlit не подавлялись |
| Импорты и зависимости | PASS | compileall, работа моделей/BI, pip check: No broken requirements found | macOS требует libomp; Docker устанавливает libgomp1 |
| CI YAML, push-trigger, pytest и build | PASS | PyYAML BaseLoader; test_ci_contract; workflow содержит push без фильтров веток/путей | Нет |
| Hosted GitHub Actions | NOT RUN | Автор ещё не выполнил личный push; badge успеха не добавлен | После push проверить /actions |
| Скрипт Compose smoke из CI, локальный запуск | PASS | scripts/check_compose.py --full: demo + полный DVC-набор, PostgreSQL, BI, повтор без дублей | Hosted CI отдельно NOT RUN |
| README и относительные ссылки | PASS | scripts/check_artifacts.py; файлы ссылок существуют | Нет |
| Mermaid и PNG | PASS | Mermaid CLI + headless Chrome; architecture.png отрендерен из architecture.md и визуально проверен | Нет |
| PPTX и PDF | PASS | Ровно 6 slides и 6 PDF pages; все slides имеют notes; имена и числа сверены с исторической оценкой | Нет |
| Проверка визуального макета | PASS | Все 6 страниц PDF отрендерены и просмотрены; размеры строк/границы объектов PPTX проверены программно | PNG: presentation/slide_01.png … slide_06.png |
| Нативный рендер в Microsoft PowerPoint | BLOCKED | Для текущей версии: AppleEvent timeout/-9074 также на подлинном шаблоне; текущий PDF создан ReportLab из общего макета | Предыдущий успешный нативный экспорт относится к версии до удаления footer |
| Выбор оформления презентации | PASS | Подлинный РТК_ИТ_ШАБЛОН_ПРЕЗЕНТАЦИЙ.pptx скачан из ссылки лекции; использованы фон, логотипы, Arial, палитра и геометрия заголовков | Источники: presentation/assets/sources.json |
| Ignore / секреты / размеры | PASS | Проверка списка изменений и ignored paths; см. security_review.json | Перед личным staging повторить визуальный просмотр |
| Git branch и origin | PASS | main; origin соответствует указанному репозиторию | Не изменены |
| Staging, commit, push | PASS | Ни одной такой команды агент не выполнял; git diff --cached пуст; изменения unstaged/untracked | Публикует только автор |

## Результаты текущих прогонов

[local_runs.json](local_runs.json) содержит реальные метрики, SHA-256 кода/данных,
версии библиотек, ОС и Python, run_id и счётчики до/после. Проверены оба пути: локальный SQLite и реальный PostgreSQL в Docker Compose.
[compose_validation.json](compose_validation.json) фиксирует runtime и полный расчёт,
[bi_recovery.json](bi_recovery.json) — восстановление BI,
[persistence_validation.json](persistence_validation.json) — сохранность volume и остановку.

| Эксперимент | Test | LR ROC-AUC / AP | XGB baseline ROC-AUC / AP | XGB tuned ROC-AUC / AP |
|---|---:|---|---|---|
| Исторический полный Linux, 22.11.2026 | 84 981 | 0,501920 / 0,024206 | 0,489984 / 0,023911 | 0,490521 / 0,023887 |
| Новый полный macOS, 05.12.2026 | 84 981 | 0,501920 / 0,024206 | 0,485164 / 0,023669 | 0,485072 / 0,023564 |
| Новый полный Linux Compose | 84 981 | 0,501920 / 0,024206 | 0,489984 / 0,023911 | 0,490521 / 0,023887 |
| Новый demo macOS | 240 | 0,561815 / 0,150536 | 0,498225 / 0,132689 | 0,511036 / 0,135532 |

Во всех полных расчётах по два кандидата поиска. На текущей платформе победил второй;
исторически — первый. Точная причина различий обучения XGBoost не установлена.
Сохранённые модели воспроизводят **свои** scores с погрешностью ≤ 6×10⁻⁸, признаки
совпадают целиком. Старые оценки и модели не переписывались. Demo — другой набор и
иная частота класса. Каждая строка таблицы — отдельный эксперимент. Новый Linux Compose воспроизвёл
исторические ROC-AUC и AP всех моделей в точности; совпали также порог и test-матрица XGBoost tuned.

## Что было исправлено при проверке

- Сначала Docker daemon был недоступен: Docker Desktop запущен, все runtime-проверки выполнены.
- Первая сборка прервалась на сетевом timeout PyPI: Dockerfile обновлён на pip 26.2.1,
  resume/retries и cache BuildKit; повторная сборка успешна.
- В macOS отсутствовал libomp: установлен через Homebrew. После установки модели запускаются.
- DVC пытался писать site-cache вне разрешённой папки: путь задан в игнорируемом
  `.dvc/config.local`, а локальный cache — в `.dvc/cache`.
- PyDrive2 получил несовместимые pyOpenSSL/cryptography: закреплены совместимые
  pyOpenSSL 24.2.1, cryptography 43.0.3, asyncssh 2.21.1 в constraints.txt.
- Streamlit AppTest разрешает относительный путь от тестового файла: используется
  абсолютный путь, вычисляемый через `__file__`, без привязки к macOS.
- Учтены новые параметры Mermaid CLI; схема действительно отрендерена, не нарисована вместо Mermaid.

## Личные действия автора

1. В текущем аудите подтверждены DVC status и локальное восстановление с совпадением SHA-256. Утверждение прежнего текста о подтверждении OAuth/push/pull студентом не подтверждается приложенным запросом и удалено; сетевой Google Drive push/pull — NOT RUN.
2. Сетевой DVC-прогон в текущей сессии не повторялся. Hosted GitHub Actions остаётся отдельно NOT RUN.
3. Для собственного просмотра: `docker compose up --build`, открыть localhost:8501.
   Runtime уже проверен; сейчас контейнеры остановлены, volume с demo/full сохранён.
   При повторном smoke используйте отдельное Compose-окружение (инструкция в README),
   чтобы не очищать текущую БД. Завершайте `docker compose down`.
4. Лично просмотреть файлы и выполнить commit/push по [manual_publish.md](manual_publish.md).
   Затем проверить hosted CI. До этого его успешное выполнение не заявляется.

Единственная ссылка для сдачи: **https://github.com/karmihkr/bda-homework-final**.


## Обновление презентации, 05.12.2026

Независимо проверено исходное состояние: 6 слайдов PPTX, 6 страниц PDF, 6 PNG и все 6 слайдов в существующем обзоре. Файловая причина отображения пяти слайдов не обнаружена; причина на стороне пользовательского просмотра не установлена.
Новый обзор имеет поля и явные номера 01/06–06/06. Структура соответствует лекции 6.2, стр. 27 и практике 6.2, стр. 8. Метрики — полный Linux Compose из compose_validation.json; macOS-расчёт не смешивается с ним.
Текущий pytest: **13 passed, 1 warning in 3.95s**; предупреждение Streamlit/NumPy о timedelta.
Подробный машинный протокол: presentation/layout_validation.json. Нативный PDF экспортирован в Microsoft PowerPoint; временная копия PPTX побайтово совпала с итоговым файлом. Все шесть страниц и обзор просмотрены. Выходов текста за страницу и пересечений текстовых строк не найдено.


### Итоговая структура и содержание

1. Прогнозирование сетевых сбоев на основе телеметрии
2. Проблема и задача
3. Архитектура решения
4. Демонстрация и результаты
5. Надёжность и эксплуатация
6. Идеи для улучшения и выводы

Итог: PPTX — 6 слайдов, PDF — 6 страниц, PNG — 6, обзор — 6 полных изображений.
Нумерация 01–06; скрытых слайдов нет. Три нежелательные фразы и дополнительные варианты отсутствуют в XML PPTX (включая notes) и текстовом слое PDF. Данные о происхождении учебного набора сохранены в технической документации и содержательных пояснениях. Секреты в XML/заметках и на скриншоте не обнаружены.

Вставлен оригинальный docs/dashboard_compose.png; SHA-256 встроенного изображения совпадает с файлом-источником. Таблица результатов относится к полному Linux Compose-прогону: 84 981 test-наблюдение, частота класса 2,43%, два кандидата поиска. Три модели ROC-AUC/AP: 0,5019/0,0242; 0,4900/0,0239; 0,4905/0,0239. Порог tuned 0,0289; 44,94 тревоги на 1000 test при validation-бюджете 20/1000. Производственное улучшение не заявляется. Отдельный macOS-прогон описан в notes и не смешивается с этим экспериментом.

Лекция 5.2 отражена через ансамбли, настройку, дисбаланс, AP, SHAP и цену FP/FN в заметках. Лекция 6.1 — слои архитектуры, модульные этапы, конфигурация, идемпотентность, логирование и Docker. Лекция 6.2 — тесты, проверки качества данных, восстановление, Git/DVC, Compose/CI и обязательная шестислайдовая структура. Отечественная альтернатива в notes — Yandex DataLens с PostgreSQL, только как возможность развития, без утверждения о внедрении. Источник: https://yandex.cloud/ru/docs/datalens/operations/connection/create-postgresql.

Подлинный шаблон доступен как Office-файл РТК_ИТ_ШАБЛОН_ПРЕЗЕНТАЦИЙ.pptx, а не native Google Slides. Он скачан через Drive, открыт и экспортирован для просмотра. Использованы его технологическая обложка, готовые логотипы, Arial, палитра и оформление заголовков/колонтитулов. Источник и хеш записаны в presentation/assets/sources.json. Содержательные схемы адаптированы к проекту; корпоративные знаки не рисовались заново.

Повторная сборка в отдельной временной папке совпала по текстам, заметкам, геометрии и хешам изображений. Команды для дальнейшего воспроизведения из корня проекта:

```bash
.venv/bin/python scripts/build_presentation.py --export-powerpoint
.venv/bin/python scripts/render_slides.py
.venv/bin/python scripts/validate_presentation.py
```

Экспорт PowerPoint на macOS требует разрешённой автоматизации приложения. Без флага создаётся PDF общего макета через ReportLab; он не выдаётся за нативный экспорт. Альтернативный флаг --export-office использует установленный LibreOffice.

### Изменённые и добавленные файлы

Все пути относительно bda-homework-final/:

- `docs/final_validation.md`
- `scripts/build_presentation.py`
- `scripts/render_slides.py`
- `scripts/validate_presentation.py`
- `presentation/BDA_Final_Defense.pptx`
- `presentation/BDA_Final_Defense.pdf`
- `presentation/layout_validation.json`
- `presentation/slide_01.png`
- `presentation/slide_02.png`
- `presentation/slide_03.png`
- `presentation/slide_04.png`
- `presentation/slide_05.png`
- `presentation/slide_06.png`
- `presentation/slides_overview.png`
- `presentation/assets/rtk_cover.png`
- `presentation/assets/rtk_logo_white.png`
- `presentation/assets/rtk_mark.png`
- `presentation/assets/sources.json`

Git staging, commit, push и изменение авторских настроек не выполнялись; Git index побайтово совпадает с сохранённым состоянием до редизайна. Все изменения оставлены в working tree.


## Актуальная проверка: footer и модель, 05.12.2026

Эта секция описывает текущие файлы и заменяет относящиеся к предыдущей версии презентации результаты выше. Подробный эксперимент: [model_improvement_report.md](model_improvement_report.md). Машинные отчёты: [model_improvement/](model_improvement/).

| Проверка | Статус | Фактическое подтверждение |
|---|---|---|
| Удаление footer | PASS | Нет подписи на всех 6 слайдах, masters/layouts и в PDF; в генераторе удалены подпись и линия footer; имя/группа видны только на титуле |
| Исходный baseline | PASS | Сохранённые Linux joblib воспроизвели reference ROC-AUC/AP; historical_baseline.json; свежий macOS fit записан отдельно |
| Повторный fit baseline | PASS | Новый повтор теми же параметрами дал max difference test-score = 0; baseline_retraining_verification.json |
| Схема и временные границы | PASS | validate_features для исходного и расширенного набора; X содержит только разрешённые 15/27/65 features |
| Защита от future leakage | PASS | Mutation-тесты всей будущей телеметрии и строки ровно в cutoff; scaler/imputer/model fit только train; ingest_ts отсутствует, реальная доступность по доставке остаётся ограничением |
| Выбор кандидата | PASS | Протокол заранее; 10 новых конфигураций; максимум validation AP; selection_frozen записан до test-прогноза; hash неизменен |
| Новые признаки | PASS | Реально рассчитаны и проверены 50 дополнительных past-only признаков; они не улучшили validation качество |
| Артефакты и реальные score | PASS | selected_model.joblib заново даёт сохранённые validation/test-score с atol=1e-12; JSON metrics пересчитаны из y/score |
| Пороги и alert budgets | PASS | 0.5 и validation 10/20/50; фиксированная top-K ёмкость; cooldown 14 дней с учётом removed_FP/lost_TP; labels не используются при принятии решения |
| Независимое улучшение | BLOCKED | Старый test уже просматривался; осталось только 6 будущих суток, нового 7-дневного holdout нет; AP interval включает ноль |
| ERROR-модели | BLOCKED | Все 2697 ERROR в единственные сутки 06.12.2025; 0 positive labels в train/val/test для горизонтов 1/3/7 |
| WARN горизонты | PASS | 1/3/7 суток оценены отдельно фиксированной LR; смена цели/горизонта не выдаётся за улучшение основной задачи |
| Смена основной модели | NOT RUN | Критерии promotion не пройдены; final_bda/pipeline.py, базовые features.py, DB/BI не менялись |
| pytest | PASS | 17 passed, 37 warnings in 3.08s; failures нет |
| Docker build / Compose | PASS | Изолированный bda-improvement-check; pipeline exit 0, db/bi healthy, HTTP 200; compose_verification.json |
| PostgreSQL / BI / повтор | PASS | BI читает 1 run / 3 model_metrics / 240 predictions; повторный pipeline сохраняет counts; отдельный PostgreSQL volume |
| Полный Compose-прогон в этой сессии | PASS | Повторный аудит: full Linux pipeline и повтор без дублей; current_compose_verification.json, 2 / 6 / 85221 |
| DVC | PASS | dvc status: up to date; локальный изолированный pull восстановил тот же SHA-256; исходные Parquet и .dvc metadata не изменены |
| Новый DVC push | NOT RUN | Не требуется: DVC-данные не менялись; Google Drive не публиковался |
| Hosted GitHub Actions | NOT RUN | Удалённый run не проверялся |
| PPTX | PASS | python-pptx: ровно 6, разделы и порядок 1–6, notes согласованы, скрытых слайдов нет |
| PDF | PASS | Ровно 6 страниц; сформирован ReportLab из того же макета; все страницы отрендерены |
| Нативный экспорт текущего PPTX | BLOCKED | PowerPoint AppleEvent timeout/-9074; повторный отказ также для исходного авторского шаблона; успех не заявляется |
| PNG и обзор | PASS | slide_01.png–slide_06.png; обзор 2×3 содержит каждый полный рендер, проверен попиксельно |
| Визуальный макет | PASS | Все 6 PNG и обзор просмотрены; текст не обрезан; пересечений текстовых строк и выхода за страницу нет |
| Слайд 4 vs evidence | PASS | ROC-AUC/AP до 6 знаков, тревоги, FP и F1 точно соответствуют model_improvement/evaluation.json; скриншот — исторический baseline BI |
| Скриншот | PASS | Оригинальный docs/dashboard_compose.png не изменён; original blob встроен, crop_top=0.22 скрывает авторскую подпись |
| Исторические результаты | PASS | Хеши preserved_before.json совпадают; reference и processed не переписаны |
| Секреты / достоверность | PASS | XML/token scan, просмотр слайдов и новых текстовых файлов; модели → score → metrics проверены, hardcoded predictions нет |
| Git index / staging | PASS | Индекс побайтово совпал со снимком до задачи; git add/commit/push/PR не выполнялись |

### Численный итог первичной задачи

Исходный XGB tuned (сохранённый Linux) → новый кандидат LR C=0.1; у каждого свой порог по validation ≤20/1000:

| Метрика | Исходный XGB | Новый кандидат LR |
|---|---:|---:|
| ROC-AUC | 0.490520884 | 0.501918419 |
| AP | 0.023886681 | 0.024205934 |
| Precision | 0.023304530 | 0.021328594 |
| Recall | 0.043036750 | 0.046421663 |
| F1 | 0.030236113 | 0.029228193 |
| FP | 3730 | 4405 |
| FN | 1979 | 1972 |
| Тревог / 1000 | 44.939457 | 52.964780 |

Уже имевшаяся LR C=1: ROC-AUC 0.501919696, AP 0.024206243 — чуть выше нового кандидата. Прирост относительно tuned XGB не является новым полезным сигналом. У кандидата хуже нагрузка от тревог; AP CI пересекает ноль. Смена основной модели отклонена по зафиксированному протоколу. На фактическом cap 20/1000 исходный XGB даёт TP=44/FP=1654, новый LR TP=34/FP=1664. Pipeline сохранён.

Точный перечень изменённых и добавленных файлов рабочего дерева: [model_improvement/changed_files.json](model_improvement/changed_files.json). В перечне есть изменения предыдущего редизайна, уже присутствовавшие до этой задачи; они оставлены для личного review автора. Основные новые файлы: final_bda/experimental_features.py, final_bda/model_improvement.py, tests/test_model_improvement.py, scripts/check_model_improvement.py, scripts/write_model_improvement_report.py, docs/model_improvement_report.md, evidence в docs/model_improvement/ и модели/прогнозы в artifacts/model_improvement_v1/. README и генератор/валидаторы презентации обновлены.


## Optional Version B — итог интеграции,06.12.2026

| Проверка | Статус | Подтверждение |
|---|---|---|
| Первоначальные модели, metrics и original data | PASS | SHA-256 сохранённых данных/моделей; точное повторение12 наборов метрик |
| Хронология, цели и feature statistics | PASS | Канонические features полностью пересобраны из telemetry/incidents в3 тестах; horizon7, отсутствие latent/scenario, mutation-тесты |
| Отрицательные контроли | PASS | 96 полных pipeline refits, protocol до запуска; широкая null-вариативность задокументирована |
| pytest | PASS | 38 passed, 1256 warnings in 6.63s |
| DVC add и local restore | PASS | Отдельный canonical.dvc; все SHA-256 после изолированного cache-pull совпали |
| Google Drive upload/auth | NOT RUN | Автор выполняет dvc push; remote configuration не изменялась |
| Default original demo | PASS | Реальный Compose pipeline exit0,3 метрики,240 прогнозов; full pytest smoke/BI пройдены |
| Optional v2 Docker/PostgreSQL | PASS | 4 runs/15 metrics/29040 predictions до и после повтора; отдельный volume |
| BI | PASS | Оба режима AppTest внутри контейнера с реальной PostgreSQL; HTTP200 |
| PPTX/PDF/PNG/overview | PASS | 6 слайдов/6 страниц/6 PNG/6 tiles; шесть PDF-рендеров просмотрены; clipping/overlap отсутствуют |
| Нативный PowerPoint current PPTX | BLOCKED | AppleEvent timeout -1712; уникальная новая копия: -9074; native visual PASS не заявляется |
| Дата титула и footer | PASS | XML/master/layout/placeholders и PDF проверены; фон титула прежний, ранее визуально проверен; title PDF просмотрен |
| Hosted CI / production | NOT RUN | Не запускались; v2 не доказательство реального эксплуатационного качества |


Полные доказательства: [v2 validation](telemetry_v2/validation.md), [runtime](telemetry_v2/runtime_verification.json), [negative controls](telemetry_v2/negative_control_report.md). Исходный pipeline и original DVC сохранены; BI добавляет явно отдельную цель. Нативный PowerPoint current export BLOCKED, итоговый PDF — ReportLab,6 страниц.
