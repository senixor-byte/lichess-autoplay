import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
import time
import webbrowser

import chess
import chess.engine


def watch_game(engine_path):
    page = Path(__file__).with_name("watch_game.html").read_bytes()
    board = chess.Board()
    moves = []
    ready = Event()
    state = b""

    def publish_state(result=None):
        nonlocal state
        state = json.dumps({
            "pieces": board.board_fen(),
            "lastMove": board.peek().uci() if moves else "",
            "moves": moves,
            "turn": "Ход белых" if board.turn else "Ход чёрных",
            "result": result,
        }, ensure_ascii=False).encode("utf-8")

    class WatchHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                body, content_type = page, "text/html; charset=utf-8"
            elif self.path == "/state":
                ready.set()
                body, content_type = state, "application/json; charset=utf-8"
            else:
                self.send_error(404)
                return

            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    publish_state()
    with ThreadingHTTPServer(("127.0.0.1", 0), WatchHandler) as server:
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            with chess.engine.SimpleEngine.popen_uci(str(engine_path.resolve()), timeout=10) as engine:
                url = f"http://127.0.0.1:{server.server_port}/"
                print(f"Смотри партию: {url}\nCtrl+C — закрыть автоигру.", flush=True)
                webbrowser.open(url)
                ready.wait()
                time.sleep(0.65)

                while True:
                    outcome = board.outcome(claim_draw=True)
                    if outcome:
                        publish_state(outcome.result())
                        break
                    result = engine.play(board, chess.engine.Limit(time=0.45))
                    moves.append(board.san(result.move))
                    board.push(result.move)
                    publish_state()
                    time.sleep(0.4)
            print("Партия закончилась. Доска доступна до Ctrl+C.", flush=True)
            Event().wait()
        finally:
            server.shutdown()
            server_thread.join()
