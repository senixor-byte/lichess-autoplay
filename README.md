# Lichess Autoplay

Локальный Stockfish играет против встроенного ИИ Lichess через Bot API. Скрипт открывает партию в браузере для просмотра.

## Установка и проверка на Windows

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

Токен вводится в PowerShell скрыто. По умолчанию партия идёт 10+5 против уровня 4. Добавь --level 8 для максимального уровня или --game ABCD1234, чтобы продолжить партию по её ID.
