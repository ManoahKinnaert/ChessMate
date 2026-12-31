# ChessMate

Real-time multiplayer chess in the browser. Built with Flask, Flask-SocketIO and python-chess.

## Features

- Two players, one room, one board — no accounts, no bots.
- Room codes: create a room, share the 6-character code, your opponent joins.
- Time controls (multiplayer only): Bullet 1+0, Blitz 3+2, Rapid 10+5, Classical 15+10.
- Server-side clocks with Fisher increment and flag detection.
- Custom-built board (no third-party UI libraries) using the provided spritesheet.

## Setup

ChessMate is a standard Python package. Install it (editable, for development) with:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Or install it straight from GitHub in any environment:

```bash
python3 -m pip install git+https://github.com/ManoahKinnaert/ChessMate.git
```

## Run

```bash
source .venv/bin/activate
chessmate
```

(equivalently: `python -m chessmate`)

The app serves on `http://0.0.0.0:5050` (both local and network). Open `http://localhost:5050` in a browser.

To play on another device, open `http://<your-ip>:5050` on that device.

## How to play

1. **Create a room** — pick a time control, get a code, share it.
2. **Join a room** — enter the code.
3. Both players navigate to the game page. Drag pieces (or click a piece then a target square) to move.

## Project layout

- `pyproject.toml` — package metadata, dependencies, `chessmate` console script.
- `chessmate/app.py` — Flask entry point, clock tick background task.
- `chessmate/game_manager.py` — in-memory game store, time controls, move validation.
- `chessmate/events.py` — SocketIO event handlers.
- `chessmate/templates/` — landing and game pages.
- `chessmate/static/css/`, `chessmate/static/js/` — custom UI.
- `chessmate/assets/Chess_Pieces_Sprite.webp` — chess piece spritesheet.

## Notes

- Games are held in memory and lost on restart.
- No persistence, no accounts.

## About this project

The entire project — code, tests and documentation — was made using AI models
(via Ollama and [OpenCode](https://opencode.ai)). It is an experiment: a quick
proof-of-concept built to try out AI-assisted development end to end, not a
production-ready chess platform. Expect rough edges.
