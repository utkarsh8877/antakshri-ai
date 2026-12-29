// The private token proves which player this browser is. It is set on create/join.
let token = null;

export function setToken(value) {
  token = value;
}

async function request(path, { method = "GET", json, form } = {}) {
  const headers = {};
  if (token) headers["X-Player-Token"] = token;
  if (json) headers["Content-Type"] = "application/json";
  const res = await fetch(`/api${path}`, {
    method,
    headers,
    body: json ? JSON.stringify(json) : form,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Something went wrong. Try again!";
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return data;
}

const roomPath = (code, action = "") => `/rooms/${encodeURIComponent(code)}${action}`;

export const getHealth = () => request("/health");
export const createRoom = (body) => request("/rooms", { method: "POST", json: body });
export const joinRoom = (code, body) => request(roomPath(code, "/join"), { method: "POST", json: body });
export const resumeRoom = (code) => request(roomPath(code));
export const leaveRoom = (code) => request(roomPath(code, "/leave"), { method: "POST" });
export const startGame = (code) => request(roomPath(code, "/start"), { method: "POST" });
export const skipTurn = (code) => request(roomPath(code, "/skip"), { method: "POST" });
// "next" pays for the next hint, "another" changes the song, "show" repeats what is already paid for.
export const getHint = (code, action) => request(roomPath(code, "/hint"), { method: "POST", json: { action } });
export const restartGame = (code) => request(roomPath(code, "/restart"), { method: "POST" });
export const markRecording = (code) => request(roomPath(code, "/recording"), { method: "POST" });

export const submitTextTurn = (code, translit_text, language_code = "unknown") =>
  request(roomPath(code, "/sing-text"), { method: "POST", json: { translit_text, language_code } });

export const sendGuess = (code, song) => request(roomPath(code, "/guess"), { method: "POST", json: { song } });

export const sendReaction = (code, emoji) => request(roomPath(code, "/react"), { method: "POST", json: { emoji } });

export function submitAudioTurn(code, blob, seconds) {
  const form = new FormData();
  // Safari records MP4, other browsers WebM.
  form.append("audio", blob, blob.type.includes("mp4") ? "singing.mp4" : "singing.webm");
  form.append("seconds", seconds.toFixed(1));
  return request(roomPath(code, "/sing-audio"), { method: "POST", form });
}
