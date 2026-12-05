# Проверки Version B

Проверки выполнены локально. FAIL контроля не скрывается; это ограничение интерпретации.

| Проверка | Статус | Подтверждение |
|---|---|---|
| Воспроизводимость генератора | PASS | Пилот 1000×126 повторён: telemetry/incidents/audit совпадают |
| Схема, timestamps, границы onset/recovery | PASS | Тесты и validate_simulation для всех3 seed |
| Постепенные и внезапные события, ложные WARN, пропуски | PASS | 37 недель инцидентов на seed; WARN пересчитаны с полным7-дневным будущим |
| Нет будущего и латентных состояний в X | PASS | Mutation-тест будущих измерений/инцидентов, тест delay registry и recovery; API не принимает audit |
| Хронологический test и frozen selection | PASS | Все3 выбора и пороги сохранены до первого test score |
| Повторное обучение | PASS | Повторный fit выбранной модели для каждого seed: validation score точно совпал |
| Модели → прогнозы → метрики и пороги | PASS | verify.py: все12 моделей, joblib reload, реальные y/score, thresholds10/20/50 |
| Сохранённые артефакты | PASS | SHA-256 artifact_manifest совпали |
| Перестановка признаков | PASS | Test AUC 0.499042 / 0.480623 / 0.487391 |
| Единичное перемешивание обучающих меток | FAIL | Не все seed близки к0.50: 0.529291 / 0.560004 / 0.401568; диагностическое ограничение, не скрыто |
| Дополнительные null-контроли | PASS | 12 заранее записанных перестановок на seed; только validation; не доказательство причины разброса |
| pytest и основной pipeline smoke | PASS | 33 passed,625 warnings in3.30s; существующие SQLite/BI/демо pipeline tests включены |
| DVC | PASS | dvc status: Data and pipelines are up to date; исходный Parquet и metadata неизменны |
| Новый DVC push | NOT RUN | v2 raw в ignored outputs; metadata отдельно; облачная публикация не выполнялась |
| Compose config | PASS | docker compose config --quiet: exit0; инфраструктура неизменна |
| Новый Docker build / runtime PostgreSQL | NOT RUN | Не требовался для изолированного эксперимента; никаких изменений DB/BI |
| Локальный v2 demo | PASS | demo --seed71201 прочитал отдельные прогнозы |
| Исходные файлы и Git index | PASS | 217 хешей совпали; README проверен по неизменному префиксу, добавлена только секция |
| Исходные JSONL | PASS | 90 SHA-256 source_manifest совпали |
| Презентация | PASS | Все файлы побайтно совпадают со снимком до задачи; не пересобиралась |
| Hosted CI / production | NOT RUN | Нет remote запусков и production рекомендаций |
