/* Landing page logic. */
const socket = io();

const tcSelect = document.getElementById('tc');
const createBtn = document.getElementById('create-btn');
const roomCodeDisplay = document.getElementById('room-code-display');
const roomCodeValue = document.getElementById('room-code-value');
const copyBtn = document.getElementById('copy-btn');
const joinCode = document.getElementById('join-code');
const joinBtn = document.getElementById('join-btn');
const joinError = document.getElementById('join-error');

let pendingCode = null;

createBtn.addEventListener('click', () => {
    socket.emit('create_room', { time_control: tcSelect.value });
});

joinBtn.addEventListener('click', () => {
    const code = joinCode.value.trim().toUpperCase();
    if (code.length < 4) {
        showError('Enter a valid room code');
        return;
    }
    socket.emit('join_room', { code });
});

joinCode.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') joinBtn.click();
});

socket.on('room_created', (data) => {
    pendingCode = data.code;
    sessionStorage.setItem('chessmate_room', data.code);
    sessionStorage.setItem('chessmate_color', 'white');
    document.getElementById('room-qr').src = `/qr/${data.code}`;
    roomCodeValue.textContent = data.code;
    roomCodeDisplay.classList.remove('hidden');
    createBtn.disabled = true;
    createBtn.textContent = 'Waiting for opponent…';
});

socket.on('room_joined', (data) => {
    sessionStorage.setItem('chessmate_room', data.code);
    sessionStorage.setItem('chessmate_color', data.my_color);
    window.location.href = `/game/${data.code}`;
});

socket.on('error', (data) => {
    showError(data.message || 'Something went wrong');
});

copyBtn.addEventListener('click', () => {
    const text = roomCodeValue.textContent;
    if (navigator.clipboard) {
        navigator.clipboard.writeText(text);
    }
    copyBtn.textContent = 'Copied!';
    setTimeout(() => (copyBtn.textContent = 'Copy'), 1500);
});

function showError(msg) {
    joinError.textContent = msg;
    joinError.classList.remove('hidden');
    setTimeout(() => joinError.classList.add('hidden'), 4000);
}
