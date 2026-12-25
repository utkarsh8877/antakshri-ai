const API_BASE = "";

export async function getHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error("Backend not reachable");
  return res.json();
}

export async function createRoom({ host_name, language_code, avatar }) {
  const res = await fetch(`${API_BASE}/api/rooms`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ host_name, language_code, avatar }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Could not create room");
  }
  return res.json();
}

export async function joinRoom(code, { player_name, language_code, avatar }) {
  const res = await fetch(`${API_BASE}/api/rooms/${encodeURIComponent(code)}/join`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ player_name, language_code, avatar }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Room not found");
  }
  return res.json();
}

export async function submitTextTurn(code, { player_id, translit_text, language_code }) {
  const res = await fetch(`${API_BASE}/api/rooms/${encodeURIComponent(code)}/sing-text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ player_id, translit_text, language_code }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Turn failed");
  }
  return res.json();
}

export async function submitAudioTurn(code, { player_id, language_code, audioBlob }) {
  const form = new FormData();
  form.append("player_id", player_id);
  form.append("language_code", language_code || "unknown");
  form.append("audio", audioBlob, "singing.webm");

  const res = await fetch(`${API_BASE}/api/rooms/${encodeURIComponent(code)}/sing-audio`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Audio upload failed");
  }
  return res.json();
}

export async function skipTurn(code) {
  const res = await fetch(`${API_BASE}/api/rooms/${encodeURIComponent(code)}/skip`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Could not skip turn");
  return res.json();
}

export function playBase64Audio(base64) {
  if (!base64) return;
  try {
    const audio = new Audio(`data:audio/wav;base64,${base64}`);
    audio.play().catch(() => {});
  } catch {
    // Autoplay blocked or unsupported browser
  }
}
