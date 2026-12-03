import argparse
import getpass
import json
import os
from pathlib import Path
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
    parser.add_argument("--level", type=int, choices=range(1, 9), default=4, help="Уровень ИИ Lichess")
    parser.add_argument("--game", help="ID партии из ссылки, чтобы продолжить после обрыва")
    args = parser.parse_args()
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
                    "level": args.level,
                    "clock.limit": 600,
                    "clock.increment": 5,
                    "variant": "standard",
                }
                with api(session, "POST", "/api/challenge/ai", data=settings) as response:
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
    except KeyboardInterrupt:
        sys.exit("\nБот остановлен.")
    except (OSError, requests.RequestException, RuntimeError, chess.engine.EngineError) as error:
        sys.exit(f"Ошибка: {error}")
