# Личная публикация проекта

Все команды в этом документе выполняет **Карина Кротова** после проверки файлов.
Агент не выполнял staging, commit, push, настройку Git identity и авторизацию GitHub.

## 1. Найти корень Git

```bash
# Из каталога big_data_hw:
cd bda-homework-final
git rev-parse --show-toplevel
```

Проверенный checkout — вложенная папка `bda-homework-final`, а не родительская
`big_data_hw`. На другом компьютере используйте путь своего checkout.

## 2. Проверить ветку и remote

```bash
git status
git branch --show-current
git remote -v
```

Ожидаются ветка `main` и `https://github.com/karmihkr/bda-homework-final.git`.
Если remote другой — остановитесь, проверьте правильность checkout. Только если
вы уверены, что это нужная локальная история, самостоятельно исправьте:

```bash
git remote set-url origin https://github.com/karmihkr/bda-homework-final.git
```

Если origin отсутствует, вместо set-url используйте `git remote add origin` с тем же URL.
Не инициализируйте новый репозиторий и не переписывайте историю.

## 3. Проверить свою Git identity

```bash
git config user.name
git config user.email
```

Если нужно, задайте **свои настоящие** имя и адрес, привязанный к GitHub, либо
свой GitHub noreply-адрес. Команды ниже содержат заполнители; замените их:

```bash
git config user.name "ВАШЕ ИМЯ"
git config user.email "ВАШ GITHUB EMAIL"
```

Агент не задаёт эти значения. Co-authored-by не добавляется.

## 4. Просмотреть изменения и секреты

```bash
git status --short --untracked-files=all
git diff --stat
git diff
```

`git diff` не показывает содержимое untracked-файлов: откройте их в редакторе.
Проверьте `.gitignore`, `.dockerignore`, `.dvc/.gitignore` и `data/.gitignore`.
Обязательно должны остаться игнорируемыми:

- `.env`, `.env.*` (кроме учебного `.env.example`);
- `.dvc/config.local`, `.dvc/cache/`, `.dvc/tmp/`, OAuth tokens и credentials;
- `dataset/`, `processed/`, `outputs/`, `data/features.parquet`, `data/audit_*/`;
- `.venv/`, `__pycache__/`, `.pytest_cache/`, `.mplconfig/`, журналы, ключи `.pem`/`.key`.

Google Drive folder ID в `.dvc/config` не является секретом. Сам факт наличия ID
не предоставляет доступ к приватной папке. Проверьте содержимое текстовых файлов,
не публикуйте токены и не добавляйте сырой набор или cache. Проверьте размеры новых
файлов: никакой файл не должен приближаться к ограничению GitHub 100 MiB.

## 5. Самостоятельно добавить проверенные результаты

После просмотра перечисленных файлов выполните **сами**:

```bash
git add README.md architecture.md architecture.png Dockerfile docker-compose.yml
git add .gitignore .dockerignore .env.example .github/workflows/ci.yml
git add .dvc .dvcignore data/.gitignore data/features.parquet.dvc data/features.manifest.json
git add final_bda scripts tests/test_final_bda.py pytest.ini
git add requirements-app.txt requirements-dev.txt constraints.txt
git add docs presentation
```

Команды используют явный список. Если вы внесли дополнительные проверенные изменения,
добавьте их отдельно. Убедитесь, что названия соответствуют `git status`.
Проверьте staging:

```bash
git diff --cached --stat
git diff --cached --name-only
git diff --cached
```

Если случайно добавили лишнее, самостоятельно выполните `git restore --staged ПУТЬ`:
это снимает staging, сохраняя локальный файл.

## 6. Создать собственный commit

```bash
git commit -m "Complete final BDA project: DVC, Docker, CI, architecture and presentation"
```

Автор commit — вы; без вымышленных соавторов и без изменения статистики вкладов.

## 7. Выполнить push со своего аккаунта

После повторной проверки origin и ветки:

```bash
git push -u origin HEAD
```

При запросе GitHub-авторизации войдите самостоятельно через штатный браузер,
Git Credential Manager или настроенный вами SSH. Не отправляйте токен или пароль в чат.
Не используйте force-push. Если сервер отклоняет push из-за новых remote-коммитов,
сначала проверьте расхождение истории; не перезаписывайте её принудительно.

## 8. Проверить публикацию

Откройте https://github.com/karmihkr/bda-homework-final и убедитесь, что видны:
README, `.dvc/config`, `data/features.parquet.dvc`, Compose, CI workflow,
`architecture.md`/PNG, PPTX и PDF с шестью слайдами.

На https://github.com/karmihkr/bda-homework-final/actions после push автоматически
запустится CI. Успех размещённого workflow до push не проверен.
Если run завершится ошибкой, сохраните лог и пришлите его для локального исправления;
следующий commit и push также выполняете вы.

## 9. Сдать проект

Единственный результат для преподавателя:

**https://github.com/karmihkr/bda-homework-final**

Отдельные архивы, Colab-ссылки и файлы презентации не заменяют эту ссылку.
