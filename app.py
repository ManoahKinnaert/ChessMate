"""ChessMate — multiplayer chess."""
import threading
import time
from flask import Flask, render_template, send_from_directory
from flask_socketio import SocketIO
from game_manager import manager
from events import register_events

ASSETS_DIR = "assets"

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["SECRET_KEY"] = "chessmate-dev-secret"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/game/<code>")
def game(code):
    return render_template("game.html", code=code.upper())


@app.route("/assets/<path:filename>")
def assets(filename):
    return send_from_directory(ASSETS_DIR, filename)


register_events(socketio)


def clock_tick():
    """Background task: emit clock updates and detect flags."""
    while True:
        time.sleep(0.5)
        for game in list(manager.games.values()):
            if game.status != "playing":
                continue
            # Check for time flags.
            for color in ("white", "black"):
                remaining = game.remaining_time(color)
                if remaining <= 0:
                    game.flag(color)
                    socketio.emit("game_over", {
                        "result": game.result,
                        "winner": game.winner,
                    }, room=game.code)
                    socketio.emit("game_state", game.public_state(None), room=game.code)
                    break
            if game.status != "playing":
                continue
            socketio.emit("clock_update", {
                "white": game.remaining_time("white"),
                "black": game.remaining_time("black"),
            }, room=game.code)


tick_thread = threading.Thread(target=clock_tick, daemon=True)
tick_thread.start()


if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)
