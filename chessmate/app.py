"""ChessMate — multiplayer chess."""
import io
import os
import socket
import threading
import time
from urllib.parse import urlparse
import qrcode
from qrcode.image.svg import SvgImage
from flask import Flask, Response, render_template, request, send_from_directory
from flask_socketio import SocketIO
from chessmate.game_manager import manager
from chessmate.events import register_events

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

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


_lan_ip_cache = None


def _lan_ip():
    """Primary LAN IP of this machine (never localhost)."""
    global _lan_ip_cache
    if _lan_ip_cache:
        return _lan_ip_cache
    ip = None
    try:
        # UDP "connect" just picks the outbound route; no traffic is sent.
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except OSError:
        pass
    if not ip or ip.startswith("127."):
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except OSError:
            ip = "127.0.0.1"
    _lan_ip_cache = ip
    return ip


@app.route("/qr/<code>")
def qr_code(code):
    if urlparse(request.host_url).hostname in ("localhost", "127.0.0.1", "::1"):
        port = urlparse(request.host_url).port or 5050
        base = f"http://{_lan_ip()}:{port}/"
    else:
        base = request.host_url
    url = base + "game/" + code.strip().upper()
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


def main():
    socketio.run(app, host="0.0.0.0", port=5050, debug=True, allow_unsafe_werkzeug=True)


if __name__ == "__main__":
    main()
