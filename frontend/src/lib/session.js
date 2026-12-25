// Remembers the current room so a page refresh puts the player back in it.
const KEY = "antakshri-session";

export function saveSession(code, token) {
  sessionStorage.setItem(KEY, JSON.stringify({ code, token }));
}

export function loadSession() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY));
  } catch {
    return null;
  }
}

export function clearSession() {
  sessionStorage.removeItem(KEY);
}
