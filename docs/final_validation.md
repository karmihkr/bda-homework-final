# Протокол итоговой проверки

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
| Google Drive remote | PASS | Default gdrive_storage → gdrive://1h1w5W4gy8waP3CuPeROZO8TsFpby-WU8 | Личный OAuth |
| dvc push в Google Drive | BLOCKED | После исправления OpenSSL дошёл до OAuth; «Failed to start a local web server» / «Failed to authenticate GDrive» в sandbox | Выполнить push в обычном терминале, завершить браузерный OAuth |
| dvc pull из Google Drive | BLOCKED | Авторизация не завершена, облачное размещение не подтверждено; pull не выдаётся за успешный | После push выполнить scripts/check_dvc_restore.py --remote |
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
| pytest | PASS | **13 passed, 1 warning in 3.02s** | Warning из Streamlit/NumPy о timedelta; тесты не подавлялись |
| Импорты и зависимости | PASS | compileall, работа моделей/BI, pip check: No broken requirements found | macOS требует libomp; Docker устанавливает libgomp1 |
| CI YAML, push-trigger, pytest и build | PASS | PyYAML BaseLoader; test_ci_contract; workflow содержит push без фильтров веток/путей | Нет |
| Hosted GitHub Actions | NOT RUN | Автор ещё не выполнил личный push; badge успеха не добавлен | После push проверить /actions |
| Скрипт Compose smoke из CI, локальный запуск | PASS | scripts/check_compose.py --full: demo + полный DVC-набор, PostgreSQL, BI, повтор без дублей | Hosted CI отдельно NOT RUN |
| README и относительные ссылки | PASS | scripts/check_artifacts.py; файлы ссылок существуют | Нет |
| Mermaid и PNG | PASS | Mermaid CLI + headless Chrome; architecture.png отрендерен из architecture.md и визуально проверен | Нет |
| PPTX и PDF | PASS | Ровно 6 slides и 6 PDF pages; все slides имеют notes; имена и числа сверены с исторической оценкой | Нет |
| Проверка визуального макета | PASS | Все 6 страниц PDF отрендерены и просмотрены; размеры строк/границы объектов PPTX проверены программно | PNG: presentation/slide_01.png … slide_06.png |
| Нативный рендер в Microsoft PowerPoint | NOT RUN | PPTX и PDF построены из общего макета; использованы python-pptx и ReportLab; автоматизация Office не выполнялась | При желании открыть PPTX в PowerPoint для финального просмотра |
| Выбор оформления презентации | PASS | Поиск подлинного шаблона РТК ИТ в проекте/родительских материалах: не найден; применён разрешённый заданием собственный стиль | Без логотипов и заявления об официальности |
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

1. Из обычного терминала активировать venv и выполнить `dvc push -r gdrive_storage`.
   Завершить браузерный вход аккаунтом с доступом к папке. Callback использует localhost:8080/8090.
   Если публичный OAuth client DVC недоступен, создать свой desktop client, включить Drive API,
   добавить себя в test users и задать client_id/secret с `--local` по README.
2. После успешного push: `python scripts/check_dvc_restore.py --remote` и `dvc status -c`.
3. Для собственного просмотра: `docker compose up --build`, открыть localhost:8501.
   Runtime уже проверен; сейчас контейнеры остановлены, volume с demo/full сохранён.
   При повторном smoke используйте отдельное Compose-окружение (инструкция в README),
   чтобы не очищать текущую БД. Завершайте `docker compose down`.
4. Лично просмотреть файлы и выполнить commit/push по [manual_publish.md](manual_publish.md).
   Затем проверить hosted CI. До этого его успешное выполнение не заявляется.

Единственная ссылка для сдачи: **https://github.com/karmihkr/bda-homework-final**.
