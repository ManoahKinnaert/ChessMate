"""In-memory game store and game logic."""
import secrets
import time
import chess

TIME_CONTROLS = {
    "bullet": {"label": "Bullet", "seconds": 60, "increment": 0},
    "blitz": {"label": "Blitz", "seconds": 180, "increment": 2},
    "rapid": {"label": "Rapid", "seconds": 600, "increment": 5},
    "classical": {"label": "Classical", "seconds": 900, "increment": 10},
}

ROOM_CODE_LENGTH = 6


class Game:
    def __init__(self, code, time_control):
        self.code = code
        self.time_control = time_control
        self.tc = TIME_CONTROLS[time_control]
        self.board = chess.Board()
        self.white_id = None
        self.black_id = None
        self.status = "waiting"  # waiting | playing | finished
        self.result = None
        self.winner = None
        self.clocks = {"white": self.tc["seconds"], "black": self.tc["seconds"]}
        self.last_move_time = None
        self.move_history = []
        self.last_move = None
        self.draw_offered = None  # color that offered the draw
        self.started_at = None

    def join(self, color, player_id):
        if color == "white" and self.white_id is None:
            self.white_id = player_id
        elif color == "black" and self.black_id is None:
            self.black_id = player_id
        else:
            return False
        if self.white_id and self.black_id:
            self.status = "playing"
            self.started_at = time.time()
            self.last_move_time = time.time()
        return True

    def get_player_color(self, player_id):
        if player_id == self.white_id:
            return "white"
        if player_id == self.black_id:
            return "black"
        return None

    def current_color(self):
        return "white" if self.board.turn == chess.WHITE else "black"

    def remaining_time(self, color):
        """Seconds remaining for a color, accounting for the current tick."""
        base = self.clocks[color]
        if self.status != "playing":
            return base
        if self.current_color() == color:
            elapsed = time.time() - self.last_move_time
            return max(0.0, base - elapsed)
        return base

    def start_turn(self, color):
        self.last_move_time = time.time()
        self.clocks[color] = self.remaining_time(color)

    def apply_move(self, player_id, move_uci):
        """Validate and apply a move. Returns (ok, message)."""
        if self.status != "playing":
            return False, "Game is not in progress"
        color = self.get_player_color(player_id)
        if color is None:
            return False, "You are not a player in this game"
        if self.current_color() != color:
            return False, "It is not your turn"
        try:
            move = chess.Move.from_uci(move_uci)
        except ValueError:
            return False, "Invalid move"
        if move not in self.board.legal_moves:
            return False, "Illegal move"
        san = self.board.san(move)
        # Tick the clock of the player who just moved.
        self.start_turn(color)
        self.board.push(move)
        self.move_history.append(san)
        self.last_move = move_uci
        self.draw_offered = None
        # Increment for the player who just moved.
        self.clocks[color] += self.tc["increment"]
        # Check for game over.
        if self.board.is_checkmate():
            self.status = "finished"
            self.winner = color
            self.result = "Checkmate"
        elif self.board.is_stalemate():
            self.status = "finished"
            self.result = "Stalemate"
        elif self.board.is_insufficient_material():
            self.status = "finished"
            self.result = "Insufficient material"
        elif self.board.is_seventyfive_moves() or self.board.is_fifty_moves():
            self.status = "finished"
            self.result = "Fifty-move rule"
        elif self.board.is_repetition(3):
            self.status = "finished"
            self.result = "Threefold repetition"
        return True, "ok"

    def flag(self, color):
        """Time ran out for a color."""
        if self.status != "playing":
            return False
        self.status = "finished"
        winner = "black" if color == "white" else "white"
        self.winner = winner
        self.result = "Time out"
        return True

    def offer_draw(self, player_id):
        color = self.get_player_color(player_id)
        if color is None or self.status != "playing":
            return False, "Not allowed"
        self.draw_offered = color
        return True, "ok"

    def respond_draw(self, player_id, accept):
        color = self.get_player_color(player_id)
        if color is None or self.status != "playing":
            return False, "Not allowed"
        if self.draw_offered is None:
            return False, "No draw offer"
        if color == self.draw_offered:
            return False, "You cannot respond to your own offer"
        if accept:
            self.status = "finished"
            self.result = "Draw by agreement"
            self.winner = None
        else:
            self.draw_offered = None
        return True, "ok"

    def resign(self, player_id):
        color = self.get_player_color(player_id)
        if color is None or self.status != "playing":
            return False, "Not allowed"
        self.status = "finished"
        self.winner = "black" if color == "white" else "white"
        self.result = "Resignation"
        return True, "ok"

    def public_state(self, viewer_id):
        return {
            "code": self.code,
            "time_control": self.time_control,
            "status": self.status,
            "result": self.result,
            "winner": self.winner,
            "board": self.board.fen(),
            "legal_moves": [m.uci() for m in self.board.legal_moves] if self.status == "playing" else [],
            "move_history": self.move_history,
            "last_move": self.last_move,
            "in_check": self.board.is_check(),
            "white_id": self.white_id,
            "black_id": self.black_id,
            "my_color": self.get_player_color(viewer_id),
            "clocks": {
                "white": self.remaining_time("white"),
                "black": self.remaining_time("black"),
            },
            "draw_offered": self.draw_offered,
            "tc": {"seconds": self.tc["seconds"], "increment": self.tc["increment"]},
        }


class GameManager:
    def __init__(self):
        self.games = {}

    def create_room(self, time_control):
        if time_control not in TIME_CONTROLS:
            return None, None
        code = self._new_code()
        game = Game(code, time_control)
        self.games[code] = game
        return game, code

    def get(self, code):
        return self.games.get(code)

    def _new_code(self):
        while True:
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(ROOM_CODE_LENGTH))
            if code not in self.games:
                return code

    def reap_stale(self):
        """Remove games that have been finished and stale for a while."""
        now = time.time()
        for code, game in list(self.games.items()):
            if game.status == "finished" and game.started_at and now - game.started_at > 3600:
                del self.games[code]


manager = GameManager()
