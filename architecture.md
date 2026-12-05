# Архитектура итоговой системы

Сплошные стрелки — данные; пунктир — управление, версии и инфраструктура.
Основной путь использует телеметрию. CDR и обращения есть в исходном наборе,
но не включаются в признаки: нет проверенного сопоставления абонента и сетевого узла.
Google Drive показан как требуемое хранилище, ожидающее личную OAuth-авторизацию.

```mermaid
---
config:
  theme: base
  themeVariables:
    fontFamily: Arial
    fontSize: 20px
    primaryColor: "#f2edff"
    primaryBorderColor: "#6b3cf0"
    lineColor: "#596176"
  flowchart:
    wrappingWidth: 150
    nodeSpacing: 30
    rankSpacing: 30
---
flowchart LR
  T["Телеметрия<br/>raw + late JSONL"] --> V["Проверка<br/>ETL · UTC"]
  V --> F["Признаки 7 суток<br/>data/<br/>features.parquet"]
  subgraph Runtime["Docker Compose"]
    M["pipeline<br/>LR / XGBoost<br/>модели + метрики"]
    DB[("db<br/>PostgreSQL")]
    BI["bi · Streamlit<br/>localhost:8501"]
    M --> DB --> BI
  end
  F --> M
  F -.-> DV["DVC<br/>metadata + cache"]
  DV -.-> G["Google Drive<br/>ID настроен<br/>OAuth BLOCKED"]
  D["Demo: те же<br/>признаки<br/>outputs/demo/"] --> M
  C["CDR + обращения<br/>есть в dataset;<br/>вне модели"]
  CI["GitHub Actions<br/>push → pytest<br/>build + smoke"] -.-> Runtime
```


[PNG-версия](architecture.png) создаётся из этого Mermaid-блока командой
`python scripts/render_architecture.py`. Проверен Mermaid CLI 12.2.0 (для его установки нужен Node.js) и Chromium/Chrome;
параметры передаются через `MMDC` и `CHROME_BIN`.

## Контракты

- История `[cutoff − 7 суток, cutoff)`, метка WARN/ERROR в `[cutoff, cutoff + 7 суток)`.
- LR и два XGBoost обучаются на train. Параметры XGBoost и порог выбираются на validation.
  Test используется только для оценки. Утечка по времени доставки не исключена: нет ingest_ts.
- Полный набор DVC восстанавливается через `dvc pull` после настройки доступа либо пересчитывается из JSONL.
- Demo генерирует независимые синтетические события и использует те же функции признаков и моделей.
  Его результаты не подтверждают качество полного эксперимента.
- `run_id` включает SHA-256 Parquet, код, конфигурацию и версии библиотек.
  Повторная запись одного запуска атомарно заменяет его строки. В PostgreSQL используется
  advisory lock; ключи таблиц не допускают дублей. Другие версии запусков сохраняются отдельно.
- Схема создаётся pipeline. База имеет healthcheck и постоянный volume. BI повторяет чтение
  каждые 10 секунд, в том числе после временной недоступности БД.
- CI не получает DVC/Google credentials и не публикует образ. Проверяет demo на малом наборе.
