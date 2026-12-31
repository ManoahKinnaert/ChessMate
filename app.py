"""ChessMate — multiplayer chess."""
import io
import threading
import time
import qrcode
from qrcode.image.svg import SvgImage
from flask import Flask, Response, render_template, request, send_from_directory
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


@app.route("/qr/<code>")
def qr_code(code):
    url = request.host_url + "game/" + code.strip().upper()
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(image_factory=SvgImage)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), content_type="image/svg+xml")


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
    socketio.run(app, host="0.0.0.0", port=5050, debug=True, allow_unsafe_werkzeug=True)
