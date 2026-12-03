# Lichess Autoplay

Локальный Stockfish играет через Bot API против встроенного ИИ Lichess или игрока, который примет нерейтинговый вызов от BOT-аккаунта. Скрипт открывает партию в браузере для просмотра.

## Запуск одной командой в PowerShell

```powershell
$d = Join-Path $env:TEMP ([guid]::NewGuid().ToString()); New-Item -ItemType Directory -Path $d | Out-Null; Invoke-WebRequest -UseBasicParsing 'https://github.com/senixor-byte/lichess-autoplay/archive/refs/heads/main.zip' -OutFile "$d\repo.zip"; Expand-Archive "$d\repo.zip" $d; powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$d\lichess-autoplay-main\check.ps1"
```

Команда скачивает репозиторий, Python и Stockfish и открывает в браузере локальную партию **Stockfish против Stockfish**. Движок ходит за обе стороны. Токен и аккаунт не нужны. Чтобы закрыть автоигру, нажми **Ctrl+C** в PowerShell.

Добавь `-Menu` в конец команды для меню Lichess или `-CheckOnly` для быстрой проверки движка. Параметр ExecutionPolicy действует только на запущенный процесс PowerShell.

## Ручная установка на Windows

Скопируй HTTPS-ссылку через **Code → HTTPS**, выполни git clone с этой ссылкой и открой получившуюся папку в PowerShell. Нужен Python 3.10 или новее. Скачай [Stockfish для Windows](https://stockfishchess.org/download/), распакуй архив и подставь путь к .exe.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\lichess_autoplay.py --check --engine "C:\путь\к\stockfish.exe"
```

Проверка покажет имя движка и пробный ход. Для неё достаточно локального Stockfish.

## Запуск партии

Создай отдельный аккаунт Lichess без сыгранных партий и выпусти [токен с правом bot:play](https://lichess.org/account/oauth/token/create?scopes[]=bot:play). Команда --upgrade необратимо переводит указанный аккаунт в BOT. Если статус BOT уже есть, пропусти эту команду.

```powershell
.\.venv\Scripts\python.exe .\lichess_autoplay.py --upgrade "НикНовогоАккаунта"
.\.venv\Scripts\python.exe .\lichess_autoplay.py --engine "C:\путь\к\stockfish.exe"
```

Токен вводится в PowerShell скрыто. По умолчанию партия идёт 10+5 против уровня 4. Добавь `--opponent НИК` для нерейтингового вызова, `--level 8` для максимального уровня ИИ или `--game ABCD1234`, чтобы продолжить партию по её ID.
