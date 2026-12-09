# Порядок работы с исходным кодом

## Ветки и слияние

Используется GitHub Flow. `main` хранит проверенные изменения. Каждая задача выполняется в отдельной ветке `feature/<тема>`, `fix/<тема>` или `docs/<тема>`. Ветка отправляется на GitHub, открывается Pull Request в `main`, после успешных проверок выполняется **Squash and merge**. Прямые изменения в `main` запрещаются правилом репозитория.

## Сообщения коммитов

Формат: `тип(область): краткое действие`, например `feat(api): add transaction reversal` или `ci: collect stage metrics`. Допустимые типы: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. Автоматическая проверка работает в GitHub Actions для каждого Push и Pull Request. Чтобы включить такую же проверку локально, один раз выполните:

```powershell
git config core.hooksPath .githooks
```

## Локальные проверки перед Pull Request

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\ruff.exe check backend scripts
.\.venv\Scripts\ruff.exe format --check backend scripts
.\.venv\Scripts\python.exe -m pytest --cov=budget --cov-branch
cd frontend
npm ci
npm run lint
npm run format:check
npm run test:render
npm run build
```

## Версии и этапы

После слияния в `main` версия помечается тегом `vMAJOR.MINOR.PATCH`, например `v0.1.0`, и оформляется как GitHub Release. Тег `stage-M4` (или запуск Actions с названием этапа) сохраняет отдельный файл метрик на момент завершения этапа. Уже прошедшие этапы не заполняются придуманными данными.
