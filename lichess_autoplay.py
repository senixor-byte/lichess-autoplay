import argparse
import getpass
import json
import os
from pathlib import Path
import re
import sys
import webbrowser

import chess
import chess.engine
import requests


LICHESS = "https://lichess.org"


def api(session, method, path, **kwargs):
    response = session.request(method, LICHESS + path, timeout=(10, 30), **kwargs)
    if not response.ok:
        try:
            detail = response.json().get("error") or response.reason
        except ValueError:
            detail = response.reason
        status = response.status_code
        response.close()
        raise RuntimeError(f"Lichess HTTP {status}: {detail}")
    return response


def challenge_player(session, username, settings):
    print(f"Отправляю нерейтинговый вызов игроку {username}.", flush=True)
    with api(
        session, "POST", f"/api/challenge/{username}", stream=True,
        data={**settings, "rated": "false", "keepAliveStream": "true"},
    ) as stream:
        game_id = None
        for line in stream.iter_lines(chunk_size=1):
            if not line:
                continue
            event = json.loads(line)
            if "id" in event:
                game_id = event["id"]
                print("Жду, пока соперник примет вызов. Ctrl+C — выйти.", flush=True)
            if "done" in event:
                if event["done"] == "accepted" and game_id:
                    return game_id
                raise RuntimeError(f"Вызов завершён: {event['done']}.")
    raise RuntimeError("Ответ на вызов не получен.")


def play(session, engine, game_id, user_id):
    color = None
    initial_fen = None
    sent_for = None
    with api(session, "GET", f"/api/bot/game/stream/{game_id}", stream=True) as stream:
        for line in stream.iter_lines(chunk_size=1):
            if not line:
                continue
            event = json.loads(line)
            if event["type"] == "gameFull":
                if event["variant"]["key"] != "standard":
                    raise RuntimeError("Скрипт поддерживает обычные шахматы.")
                for side in ("white", "black"):
                    if event.get(side, {}).get("id", "").lower() == user_id:
                        color = side == "white"
                        break
                if color is None:
                    raise RuntimeError("Этот BOT-аккаунт не участвует в партии.")
                initial_fen = event["initialFen"]
                state = event["state"]
            elif event["type"] == "gameState":
                state = event
            else:
                continue

            if state["status"] not in ("created", "started"):
                print(f"Партия закончилась ({state['status']}).")
                return

            moves = tuple(state["moves"].split())
            if moves == sent_for:
                continue
            board = chess.Board() if initial_fen == "startpos" else chess.Board(initial_fen)
            for move in moves:
                board.push_uci(move)
            if board.turn != color or not any(board.legal_moves):
                continue

            remaining = state["wtime" if color else "btime"] / 1000
            think_time = min(0.8, max(0.01, remaining * 0.05))
            result = engine.play(board, chess.engine.Limit(time=think_time))
            move = result.move.uci()
            with api(session, "POST", f"/api/bot/game/{game_id}/move/{move}"):
                sent_for = moves
            print(f"{board.fullmove_number}. {board.san(result.move)}", flush=True)

    raise RuntimeError(f"Поток партии прервался. Перезапусти скрипт с --game {game_id}.")


def main():
    parser = argparse.ArgumentParser(description="Stockfish играет против ИИ Lichess через Bot API.")
    parser.add_argument("--engine", type=Path, help="Путь к stockfish.exe")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--upgrade", metavar="USERNAME", help="Необратимо перевести указанный аккаунт в BOT")
    mode.add_argument("--check", action="store_true", help="Проверить Stockfish локально, без токена")
    mode.add_argument("--watch", action="store_true", help="Смотреть локальную автоигру без токена")
    mode.add_argument("--menu", action="store_true", help="Открыть Lichess и выбрать режим")
    mode.add_argument("--opponent", metavar="USERNAME", help="Вызвать игрока на нерейтинговую партию")
    parser.add_argument("--level", type=int, choices=range(1, 9), default=4, help="Уровень ИИ Lichess")
    parser.add_argument("--game", help="ID партии из ссылки, чтобы продолжить после обрыва")
    args = parser.parse_args()
    if args.menu:
        print(f"Открываю {LICHESS}", flush=True)
        webbrowser.open(LICHESS)
        print("\n1 — Играть против ИИ\n2 — Вызвать игрока\n3 — Проверить Stockfish\n4 — Настроить BOT-аккаунт\n5 — Смотреть автоигру без токена\n0 — Выйти")
        choice = input("Режим: ").strip()
        while choice not in {"0", "1", "2", "3", "4", "5"}:
            choice = input("Введи цифру от 0 до 5: ").strip()
        if choice == "0":
            return
        if choice == "1":
            level = input("Уровень ИИ от 1 до 8 [4]: ").strip() or "4"
            while level not in "12345678" or len(level) != 1:
                level = input("Введи цифру от 1 до 8: ").strip()
            args.level = int(level)
        if choice == "2":
            args.opponent = input("Ник соперника на Lichess: ").strip()
        if choice == "3":
            args.check = True
        if choice == "4":
            print("Этот шаг необратимо переводит новый аккаунт Lichess в BOT.")
            webbrowser.open(f"{LICHESS}/account/oauth/token/create?scopes[]=bot:play")
            args.upgrade = input("Ник нового аккаунта или Enter для выхода: ").strip()
            if not args.upgrade:
                return
        if choice == "5":
            args.watch = True
    if args.opponent is not None and not re.fullmatch(r"[A-Za-z0-9_-]+", args.opponent):
        parser.error("Укажи ник игрока Lichess.")
    if not args.upgrade and (args.engine is None or not args.engine.is_file()):
        parser.error("Укажи путь к Stockfish через --engine.")
    if args.game and (len(args.game) != 8 or not args.game.isascii() or not args.game.isalnum()):
        parser.error("--game принимает 8 символов из ссылки на партию.")

    if args.check:
        board = chess.Board()
        with chess.engine.SimpleEngine.popen_uci(str(args.engine.resolve()), timeout=10) as engine:
            result = engine.play(board, chess.engine.Limit(time=0.1))
            if result.move not in board.legal_moves:
                raise RuntimeError("Движок не вернул легальный ход.")
            print(f"OK — {engine.id.get('name', 'UCI-движок')}, пробный ход {board.san(result.move)}.")
        return

    if args.watch:
        from watch_game import watch_game

        watch_game(args.engine)
        return

    token = (os.environ.get("LICHESS_BOT_TOKEN") or getpass.getpass("Токен Lichess (bot:play): ")).strip()
    if not token:
        parser.error("Нужен токен Lichess с разрешением bot:play.")

    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {token}"
        with api(session, "GET", "/api/account") as response:
            account = response.json()
        if args.upgrade:
            if account["id"].lower() != args.upgrade.lower():
                raise RuntimeError(f"Этот токен принадлежит аккаунту {account['username']}.")
            if account.get("title") != "BOT":
                with api(session, "POST", "/api/bot/account/upgrade", data=b""):
                    pass
            print(f"{account['username']} — BOT.")
            return
        if account.get("title") != "BOT":
            raise RuntimeError("Нужен отдельный аккаунт Lichess со статусом BOT.")

        with chess.engine.SimpleEngine.popen_uci(str(args.engine.resolve())) as engine:
            game_id = args.game
            if game_id is None:
                settings = {
                    "clock.limit": 600,
                    "clock.increment": 5,
                    "variant": "standard",
                }
                if args.opponent:
                    game_id = challenge_player(session, args.opponent, settings)
                else:
                    with api(session, "POST", "/api/challenge/ai", data={**settings, "level": args.level}) as response:
                        game_id = response.json()["id"]

            url = f"{LICHESS}/{game_id}"
            print(f"Смотри партию: {url}", flush=True)
            webbrowser.open(url)
            try:
                play(session, engine, game_id, account["id"].lower())
            except (requests.RequestException, RuntimeError, chess.engine.EngineError):
                print(f"Чтобы продолжить эту партию, добавь --game {game_id}.", file=sys.stderr)
                raise


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nБот остановлен.")
    except (OSError, requests.RequestException, RuntimeError, chess.engine.EngineError) as error:
        sys.exit(f"Ошибка: {error}")
