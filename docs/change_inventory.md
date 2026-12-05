# Точный перечень изменений

Изменены 5 ранее существовавших файлов; созданы 58 новых файлов для публикации. Все изменения unstaged/untracked; список не включает игнорируемые данные, cache и окружение.

## Изменённые файлы

| Путь |
|---|
| [.dockerignore](../.dockerignore) |
| [.gitignore](../.gitignore) |
| [Dockerfile](../Dockerfile) |
| [README.md](../README.md) |
| [architecture.md](../architecture.md) |

## Новые файлы

| Путь |
|---|
| [.dvc/.gitignore](../.dvc/.gitignore) |
| [.dvc/config](../.dvc/config) |
| [.dvcignore](../.dvcignore) |
| [.env.example](../.env.example) |
| [.github/workflows/ci.yml](../.github/workflows/ci.yml) |
| [architecture.png](../architecture.png) |
| [constraints.txt](../constraints.txt) |
| [data/.gitignore](../data/.gitignore) |
| [data/features.manifest.json](../data/features.manifest.json) |
| [data/features.parquet.dvc](../data/features.parquet.dvc) |
| [docker-compose.yml](../docker-compose.yml) |
| [docs/bi_recovery.json](../docs/bi_recovery.json) |
| [docs/change_inventory.md](../docs/change_inventory.md) |
| [docs/compose_validation.json](../docs/compose_validation.json) |
| [docs/dashboard_compose.png](../docs/dashboard_compose.png) |
| [docs/dashboard_demo.png](../docs/dashboard_demo.png) |
| [docs/features.md](../docs/features.md) |
| [docs/final_validation.md](../docs/final_validation.md) |
| [docs/local_runs.json](../docs/local_runs.json) |
| [docs/manual_publish.md](../docs/manual_publish.md) |
| [docs/persistence_validation.json](../docs/persistence_validation.json) |
| [docs/preservation.json](../docs/preservation.json) |
| [docs/previous/Dockerfile](../docs/previous/Dockerfile) |
| [docs/previous/README.md](../docs/previous/README.md) |
| [docs/previous/architecture.md](../docs/previous/architecture.md) |
| [docs/reference/artifact_verification.json](../docs/reference/artifact_verification.json) |
| [docs/reference/evaluation.json](../docs/reference/evaluation.json) |
| [docs/reference/package_versions.json](../docs/reference/package_versions.json) |
| [docs/reference/selection_frozen.json](../docs/reference/selection_frozen.json) |
| [docs/reference/split_summary.json](../docs/reference/split_summary.json) |
| [docs/security_review.json](../docs/security_review.json) |
| [final_bda/__init__.py](../final_bda/__init__.py) |
| [final_bda/dashboard.py](../final_bda/dashboard.py) |
| [final_bda/database.py](../final_bda/database.py) |
| [final_bda/features.py](../final_bda/features.py) |
| [final_bda/pipeline.py](../final_bda/pipeline.py) |
| [presentation/BDA_Final_Defense.pdf](../presentation/BDA_Final_Defense.pdf) |
| [presentation/BDA_Final_Defense.pptx](../presentation/BDA_Final_Defense.pptx) |
| [presentation/layout_validation.json](../presentation/layout_validation.json) |
| [presentation/slide_01.png](../presentation/slide_01.png) |
| [presentation/slide_02.png](../presentation/slide_02.png) |
| [presentation/slide_03.png](../presentation/slide_03.png) |
| [presentation/slide_04.png](../presentation/slide_04.png) |
| [presentation/slide_05.png](../presentation/slide_05.png) |
| [presentation/slide_06.png](../presentation/slide_06.png) |
| [presentation/slides_overview.png](../presentation/slides_overview.png) |
| [pytest.ini](../pytest.ini) |
| [requirements-app.txt](../requirements-app.txt) |
| [requirements-dev.txt](../requirements-dev.txt) |
| [scripts/build_presentation.py](../scripts/build_presentation.py) |
| [scripts/capture_dashboard.py](../scripts/capture_dashboard.py) |
| [scripts/check_artifacts.py](../scripts/check_artifacts.py) |
| [scripts/check_bi_recovery.py](../scripts/check_bi_recovery.py) |
| [scripts/check_compose.py](../scripts/check_compose.py) |
| [scripts/check_dvc_restore.py](../scripts/check_dvc_restore.py) |
| [scripts/render_architecture.py](../scripts/render_architecture.py) |
| [scripts/render_slides.py](../scripts/render_slides.py) |
| [tests/test_final_bda.py](../tests/test_final_bda.py) |

## Локальные результаты вне Git

- `data/features.parquet`: полный набор через DVC; `data/audit_full/`: аудит генерации.
- `.dvc/cache/`, `.dvc/tmp/`, `.dvc/config.local`: служебные данные и локальная конфигурация.
- `.venv/`: установленные зависимости Python 3.12.
- `outputs/verified-demo/`, `outputs/verified-full/`: проверенные локальные расчёты SQLite.
- `outputs/demo/`, `outputs/compose-full/`: реальные расчёты из Docker Compose.
- PostgreSQL volume `bda-final_postgres_data`: сохранённые результаты demo и full.

Исторические `dataset/`, `processed/`, исходные аналитические скрипты, config.json, тесты и generator сохранены. Изначальные README, архитектура и Dockerfile скопированы в `docs/previous/`. Агент не выполнял staging, commit, push и не менял Git identity/remote.
