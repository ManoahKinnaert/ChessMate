"""SocketIO event handlers."""
import time
from flask import request
from flask_socketio import emit, join_room as sio_join_room, leave_room as sio_leave_room
from chessmate.game_manager import manager, TIME_CONTROLS



def emit_state(socketio, game):
    """Emit per-player game_state to each player in the room."""
    for color, sid in (("white", game.white_id), ("black", game.black_id)):
        if not sid:
            continue
        socketio.emit("game_state", game.public_state(sid), to=sid)


def register_events(socketio):
    @socketio.on("create_room")
    def on_create_room(data):
        tc = data.get("time_control") if isinstance(data, dict) else None
        if tc not in TIME_CONTROLS:
            emit("error", {"message": "Invalid time control"})
            return
        game, code = manager.create_room(tc)
        sio_join_room(code)
        game.white_id = request.sid
        game.status = "waiting"
        emit("room_created", {"code": code, "my_color": "white", "time_control": tc})

    @socketio.on("join_room")
    def on_join_room(data):
        code = (data.get("code") or "").strip().upper()
        color = data.get("color") if isinstance(data, dict) else None
        game = manager.get(code)
        if game is None:
            emit("error", {"message": "Room not found"})
            return
        if game.status == "finished":
            emit("error", {"message": "This room has ended"})
            return
        if game.white_id == request.sid:
            sio_join_room(code)
            emit("room_joined", {"code": code, "my_color": "white"})
            return
        if game.black_id == request.sid:
            sio_join_room(code)
            emit("room_joined", {"code": code, "my_color": "black"})
            return

        # New sid: assign the color the client claims.
        if color not in ("white", "black"):
            if game.black_id is None:
                color = "black"
            elif game.white_id is None:
                color = "white"
            else:
                emit("error", {"message": "Room is full"})
                return

        if color == "white":
            game.white_id = request.sid
        else:
            game.black_id = request.sid

        sio_join_room(code)

        if game.white_id and game.black_id and game.status == "waiting":
            game.status = "playing"
            game.started_at = time.time()
            game.last_move_time = time.time()

        emit("room_joined", {"code": code, "my_color": color})
        # Notify the existing white player (creator) if the new join is the black player.
        if color == "black" and game.white_id and game.white_id != request.sid:
            socketio.emit("room_joined", {"code": code, "my_color": "white"}, to=game.white_id)
        emit_state(socketio, game)

    @socketio.on("make_move")
    def on_make_move(data):
        code = (data.get("code") or "").strip().upper()
        move_uci = data.get("move")
        game = manager.get(code)
        if game is None:
            emit("error", {"message": "Room not found"})
            return
        ok, message = game.apply_move(request.sid, move_uci)
        if not ok:
            emit("error", {"message": message})
            return
        emit_state(socketio, game)
        if game.status == "finished":
            socketio.emit("game_over", {
                "result": game.result,
                "winner": game.winner,
            }, room=code)

    @socketio.on("resign")
    def on_resign(data):
        code = (data.get("code") or "").strip().upper()
        game = manager.get(code)
        if game is None:
            return
        ok, _ = game.resign(request.sid)
        if not ok:
            emit("error", {"message": "Not allowed"})
            return
        emit_state(socketio, game)
        socketio.emit("game_over", {"result": game.result, "winner": game.winner}, room=code)

    @socketio.on("offer_draw")
    def on_offer_draw(data):
        code = (data.get("code") or "").strip().upper()
        game = manager.get(code)
        if game is None:
            return
        ok, _ = game.offer_draw(request.sid)
        if not ok:
            emit("error", {"message": "Not allowed"})
            return
        emit_state(socketio, game)

    @socketio.on("respond_draw")
    def on_respond_draw(data):
        code = (data.get("code") or "").strip().upper()
        accept = bool(data.get("accept"))
        game = manager.get(code)
        if game is None:
            return
        ok, _ = game.respond_draw(request.sid, accept)
        if not ok:
            emit("error", {"message": "Not allowed"})
            return
        emit_state(socketio, game)
        if game.status == "finished":
            socketio.emit("game_over", {"result": game.result, "winner": game.winner}, room=code)

    @socketio.on("leave_room")
    def on_leave_room(data):
        code = (data.get("code") or "").strip().upper()
        game = manager.get(code)
        if game is None:
            return
        color = game.get_player_color(request.sid)
        sio_leave_room(code)
        if color == "white":
            game.white_id = None
        elif color == "black":
            game.black_id = None
        if game.white_id is None or game.black_id is None:
            game.status = "waiting"
            game.started_at = None
            game.last_move_time = None
            game.board = __import__("chess").Board()
            game.move_history = []
            game.clocks = {"white": game.tc["seconds"], "black": game.tc["seconds"]}
            game.draw_offered = None
        emit_state(socketio, game)

    @socketio.on("get_state")
    def on_get_state(data):
        code = (data.get("code") or "").strip().upper()
        game = manager.get(code)
        if game is None:
            emit("error", {"message": "Room not found"})
            return
        emit("game_state", game.public_state(request.sid))

    @socketio.on("disconnect")
    def on_disconnect():
        # Free the seat held by this sid so the player can reclaim it
        # after a page navigation (which creates a new sid), keeping
        # the board and clocks intact.
        for game in manager.games.values():
            if game.white_id == request.sid:
                game.white_id = None
            if game.black_id == request.sid:
                game.black_id = None
