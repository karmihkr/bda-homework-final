# Итоговая проверка Version B и optional интеграции

Дата:06.12.2026. Прежний протокол сохранён в integration_previous/validation.md.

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
| Git index / старые данные и модели | PASS | SHA-256 сохранены; только разрешённые интеграционные изменения |
| Секреты | PASS | Текстовые/XML token checks; credentials не добавлены |

Тестовый Compose остановлен; его volume сохранён. Полный список изменений: integration_changed_files.json.
