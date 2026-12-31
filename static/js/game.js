/* Game page logic — custom chessboard, no third-party libs. */
const socket = io();
const code = window.location.pathname.split('/').pop().toUpperCase();

const boardEl = document.getElementById('board');
const moveListEl = document.getElementById('move-list');
const statusBanner = document.getElementById('status-banner');
const meClock = document.getElementById('me-clock');
const opponentClock = document.getElementById('opponent-clock');
const meSub = document.getElementById('me-sub');
const meAvatar = document.getElementById('me-avatar');
const opponentName = document.getElementById('opponent-name');
const opponentSub = document.getElementById('opponent-sub');
const opponentAvatar = document.getElementById('opponent-avatar');
const drawOfferBar = document.getElementById('draw-offer-bar');
const resignBtn = document.getElementById('resign-btn');
const drawBtn = document.getElementById('draw-btn');
const acceptDrawBtn = document.getElementById('accept-draw-btn');
const declineDrawBtn = document.getElementById('decline-draw-btn');

const FILES = 'abcdefgh';
const GLYPHS = {
    white: { king: '♔', queen: '♕', bishop: '♗', knight: '♘', rook: '♖', pawn: '♙' },
    black: { king: '♚', queen: '♛', bishop: '♝', knight: '♞', rook: '♜', pawn: '♟' },
};

let state = null;
let myColor = null;
let orientation = 'white'; // which color is at the bottom
let selectedSquare = null;
let dragSource = null;
let dragging = false;
let dragOffset = { x: 0, y: 0 };
let dragPieceEl = null;
let dragStartPos = null;
let justDragged = false;

/* ---------- helpers ---------- */
function fenToBoard(fen) {
    // Returns a map from "file,rank" (e.g. "e2") to { color, type }
    const board = {};
    const rows = fen.split(' ')[0].split('/');
    for (let r = 0; r < 8; r++) {
        const rank = 8 - r;
        let file = 0;
        for (const ch of rows[r]) {
            if (/[0-9]/.test(ch)) {
                file += parseInt(ch, 10);
            } else {
                const color = ch === ch.toUpperCase() ? 'white' : 'black';
                const type = ch.toLowerCase();
                const map = { k: 'king', q: 'queen', b: 'bishop', n: 'knight', r: 'rook', p: 'pawn' };
                board[FILES[file] + rank] = { color, type: map[type] };
                file++;
            }
        }
    }
    return board;
}

function squareToIndex(sq) {
    const file = FILES.indexOf(sq[0]);
    const rank = parseInt(sq[1], 10);
    return { file, rank };
}

function indexToSquare(file, rank) {
    return FILES[file] + rank;
}

function squareColor(sq) {
    const { file, rank } = squareToIndex(sq);
    return (file + rank) % 2 === 0 ? 'dark' : 'light';
}

function displaySquares() {
    // Returns ordered list of squares top-left -> bottom-right for current orientation.
    const squares = [];
    const whiteAtBottom = orientation === 'white';
    for (let row = 0; row < 8; row++) {
        for (let col = 0; col < 8; col++) {
            const file = whiteAtBottom ? col : 7 - col;
            const rank = whiteAtBottom ? 8 - row : row + 1;
            squares.push(indexToSquare(file, rank));
        }
    }
    return squares;
}

/* ---------- rendering ---------- */
function renderBoard() {
    if (!state) return;
    const board = fenToBoard(state.board);
    const squares = displaySquares();
    const lastMove = state.move_history.length > 0 ? state.move_history[state.move_history.length - 1] : null;
    // Extract last move from SAN is unreliable; use board FEN only.

    boardEl.innerHTML = '';
    const grid = document.createElement('div');
    grid.className = 'board-grid';

    for (const sq of squares) {
        const { file, rank } = squareToIndex(sq);
        const cell = document.createElement('div');
        cell.className = 'square ' + squareColor(sq);
        cell.dataset.square = sq;

        // coordinates
        if (file === 0 || file === 7) {
            const coord = document.createElement('span');
            coord.className = 'coord rank';
            coord.textContent = rank;
            cell.appendChild(coord);
        }
        if (rank === 1 || rank === 8) {
            const coord = document.createElement('span');
            coord.className = 'coord file';
            coord.textContent = FILES[file];
            cell.appendChild(coord);
        }

        if (selectedSquare === sq) cell.classList.add('selected');

        grid.appendChild(cell);
    }

    // last-move highlight: track via state.last_move (set by server)
    if (state.last_move) {
        const from = state.last_move.slice(0, 2);
        const to = state.last_move.slice(2, 4);
        for (const sq of [from, to]) {
            const cell = grid.querySelector(`[data-square="${sq}"]`);
            if (cell) cell.classList.add('last-move');
        }
    }

    boardEl.appendChild(grid);

    // pieces layer
    const pieceLayer = document.createElement('div');
    pieceLayer.className = 'piece-layer';
    for (const [sq, piece] of Object.entries(board)) {
        const el = document.createElement('div');
        el.className = `piece ${piece.color}-${piece.type}`;
        const { file, rank } = squareToIndex(sq);
        const whiteAtBottom = orientation === 'white';
        const col = whiteAtBottom ? file : 7 - file;
        const row = whiteAtBottom ? 8 - rank : rank - 1;
        el.style.left = `${col * 12.5}%`;
        el.style.top = `${row * 12.5}%`;
        el.dataset.square = sq;
        el.dataset.color = piece.color;
        el.dataset.type = piece.type;
        pieceLayer.appendChild(el);
    }
    boardEl.appendChild(pieceLayer);

    // check highlight: find king in check
    const turn = state.board.split(' ')[1] === 'w' ? 'white' : 'black';
    if (state.in_check) {
        const kingSq = findKing(board, turn);
        if (kingSq) {
            const cell = grid.querySelector(`[data-square="${kingSq}"]`);
            if (cell) cell.classList.add('in-check');
        }
    }

    // move list
    renderMoveList(state.move_history);

    // status
    renderStatus();
}

function findKing(board, color) {
    for (const [sq, piece] of Object.entries(board)) {
        if (piece.color === color && piece.type === 'king') return sq;
    }
    return null;
}

function renderMoveList(history) {
    moveListEl.innerHTML = '';
    const pairs = [];
    for (let i = 0; i < history.length; i += 2) {
        pairs.push({ n: i / 2 + 1, white: history[i], black: history[i + 1] || '' });
    }
    for (const pair of pairs) {
        const row = document.createElement('div');
        row.className = 'move-row';
        row.innerHTML = `<span class="num">${pair.n}.</span><span class="mv">${pair.white}</span><span class="mv">${pair.black}</span>`;
        moveListEl.appendChild(row);
    }
    moveListEl.scrollTop = moveListEl.scrollHeight;
}

function renderStatus() {
    if (state.status === 'finished') {
        statusBanner.textContent = state.winner
            ? (state.winner === myColor ? 'You win!' : 'You lose') + ` — ${state.result}`
            : `Draw — ${state.result}`;
        statusBanner.classList.add('finished');
    } else if (state.status === 'playing') {
        const turn = state.board.split(' ')[1] === 'w' ? 'white' : 'black';
        statusBanner.textContent = turn === myColor ? 'Your turn' : 'Opponent’s turn';
        statusBanner.classList.remove('finished');
    } else {
        statusBanner.textContent = 'Waiting for opponent…';
        statusBanner.classList.remove('finished');
    }

    // draw offer bar
    if (state.draw_offered && state.draw_offered !== myColor) {
        drawOfferBar.classList.remove('hidden');
    } else {
        drawOfferBar.classList.add('hidden');
    }

    // resign/draw buttons disabled when finished
    resignBtn.disabled = state.status !== 'playing';
    drawBtn.disabled = state.status !== 'playing';
}

/* ---------- clocks ---------- */
function formatClock(seconds) {
    const s = Math.max(0, Math.ceil(seconds));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${r.toString().padStart(2, '0')}`;
}

function renderClocks() {
    if (!state) return;
    const clocks = state.clocks;
    const meClockVal = myColor === 'white' ? clocks.white : clocks.black;
    const oppClockVal = myColor === 'white' ? clocks.black : clocks.white;
    meClock.textContent = formatClock(meClockVal);
    opponentClock.textContent = formatClock(oppClockVal);
    meClock.classList.toggle('low', meClockVal < 30);
    opponentClock.classList.toggle('low', oppClockVal < 30);
    const turn = state.board.split(' ')[1] === 'w' ? 'white' : 'black';
    const playing = state.status === 'playing';
    meClock.classList.toggle('active', playing && turn === myColor);
    opponentClock.classList.toggle('active', playing && turn !== myColor);
}

/* ---------- input: click & drag ---------- */
function squareFromEvent(e) {
    const el = document.elementFromPoint(e.clientX, e.clientY);
    if (!el) return null;
    const cell = el.closest('.square');
    return cell ? cell.dataset.square : null;
}

function onPointerDown(e) {
    if (!state || state.status !== 'playing') return;
    const sq = squareFromEvent(e);
    if (!sq) return;
    const board = fenToBoard(state.board);
    const piece = board[sq];
    if (!piece || piece.color !== myColor) return;
    const turn = state.board.split(' ')[1] === 'w' ? 'white' : 'black';
    if (turn !== myColor) return;

    selectedSquare = sq;
    dragSource = sq;
    dragging = true;
    dragStartPos = { x: e.clientX, y: e.clientY };
    dragOffset = { x: 0, y: 0 };

    // create drag piece
    dragPieceEl = document.createElement('div');
    dragPieceEl.className = `piece ${piece.color}-${piece.type} dragging`;
    const rect = boardEl.getBoundingClientRect();
    const size = rect.width / 8;
    dragPieceEl.style.width = size + 'px';
    dragPieceEl.style.height = size + 'px';
    dragPieceEl.style.left = (e.clientX - rect.left - size / 2) + 'px';
    dragPieceEl.style.top = (e.clientY - rect.top - size / 2) + 'px';
    boardEl.appendChild(dragPieceEl);

    e.preventDefault();
}

function onPointerMove(e) {
    if (!dragging || !dragPieceEl) return;
    const rect = boardEl.getBoundingClientRect();
    const size = rect.width / 8;
    dragPieceEl.style.left = (e.clientX - rect.left - size / 2) + 'px';
    dragPieceEl.style.top = (e.clientY - rect.top - size / 2) + 'px';
}

function onPointerUp(e) {
    if (!dragging) return;
    dragging = false;
    if (dragPieceEl) { dragPieceEl.remove(); dragPieceEl = null; }
    const target = squareFromEvent(e);
    const source = dragSource;
    dragSource = null;

    const moved = dragStartPos
        ? Math.hypot(e.clientX - dragStartPos.x, e.clientY - dragStartPos.y) > 8
        : true;
    dragStartPos = null;

    if (moved && target && target !== source) {
        justDragged = true;
        tryMove(source, target);
        selectedSquare = null;
        renderBoard();
    }
}

function onClick(e) {
    if (justDragged) { justDragged = false; return; }
    if (!state || state.status !== 'playing') return;
    const sq = squareFromEvent(e);
    if (!sq) return;
    const board = fenToBoard(state.board);
    const turn = state.board.split(' ')[1] === 'w' ? 'white' : 'black';
    if (turn !== myColor) return;

    if (selectedSquare && selectedSquare !== sq) {
        const piece = board[selectedSquare];
        if (piece && piece.color === myColor) {
            tryMove(selectedSquare, sq);
            selectedSquare = null;
            renderBoard();
            return;
        }
    }
    if (selectedSquare === sq) {
        selectedSquare = null;
        renderBoard();
        return;
    }
    const piece = board[sq];
    if (piece && piece.color === myColor) {
        selectedSquare = sq;
        renderBoard();
    }
}

function tryMove(from, to) {
    // Find legal move via server validation; we don't track legal moves client-side.
    const uci = from + to + (needsPromotion(from, to) ? 'q' : '');
    socket.emit('make_move', { code, move: uci });
}

function needsPromotion(from, to) {
    // Check if the move is a pawn reaching the back rank.
    const board = fenToBoard(state.board);
    const piece = board[from];
    if (!piece || piece.type !== 'pawn') return false;
    const targetRank = parseInt(to[1], 10);
    if (piece.color === 'white' && targetRank === 8) return true;
    if (piece.color === 'black' && targetRank === 1) return true;
    return false;
}

/* ---------- events ---------- */
boardEl.addEventListener('pointerdown', onPointerDown);
window.addEventListener('pointermove', onPointerMove);
window.addEventListener('pointerup', onPointerUp);
boardEl.addEventListener('click', onClick);

resignBtn.addEventListener('click', () => socket.emit('resign', { code }));
drawBtn.addEventListener('click', () => socket.emit('offer_draw', { code }));
acceptDrawBtn.addEventListener('click', () => socket.emit('respond_draw', { code, accept: true }));
declineDrawBtn.addEventListener('click', () => socket.emit('respond_draw', { code, accept: false }));

socket.on('room_joined', (data) => {
    // After joining, server emits game_state; nothing extra needed here.
});

socket.on('game_state', (data) => {
    state = data;
    myColor = data.my_color;
    orientation = myColor;
    if (myColor === 'white') {
        meAvatar.textContent = '♔';
        opponentAvatar.textContent = '♚';
        meSub.textContent = 'White';
        opponentSub.textContent = 'Black';
    } else {
        meAvatar.textContent = '♚';
        opponentAvatar.textContent = '♔';
        meSub.textContent = 'Black';
        opponentSub.textContent = 'White';
    }
    renderBoard();
    renderClocks();
});

socket.on('clock_update', (data) => {
    if (!state) return;
    state.clocks = { white: data.white, black: data.black };
    renderClocks();
});

socket.on('game_over', (data) => {
    if (!state) return;
    state.status = 'finished';
    state.result = data.result;
    state.winner = data.winner;
    renderBoard();
});

socket.on('error', (data) => {
    statusBanner.textContent = data.message || 'Error';
    setTimeout(() => renderStatus(), 2500);
});

/* ---------- init ---------- */
socket.on('connect', () => {
    const color = sessionStorage.getItem('chessmate_room') === code
        ? (sessionStorage.getItem('chessmate_color') || undefined)
        : undefined;
    socket.emit('join_room', { code, color });
});
