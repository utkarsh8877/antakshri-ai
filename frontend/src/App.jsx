import React, { useEffect, useRef, useState } from "react";
import Confetti from "./components/Confetti.jsx";
import MicRecorder from "./components/MicRecorder.jsx";
import {
  createRoom,
  getHealth,
  joinRoom,
  playBase64Audio,
  skipTurn,
  submitAudioTurn,
  submitTextTurn,
} from "./lib/api.js";
import { AVATARS, DEMO_CLIPS, LANGUAGES } from "./lib/languages.js";

export default function App() {
  const [health, setHealth] = useState(null);
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState(AVATARS[0]);
  const [language, setLanguage] = useState("hi-IN");
  const [joinCode, setJoinCode] = useState("");
  const [lobbyError, setLobbyError] = useState("");
  const [busy, setBusy] = useState(false);

  const [room, setRoom] = useState(null);
  const [me, setMe] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [confettiKey, setConfettiKey] = useState(0);
  const [copied, setCopied] = useState(false);

  const [typedLyric, setTypedLyric] = useState("");
  const [typedLang, setTypedLang] = useState("unknown");

  const wsRef = useRef(null);

  useEffect(() => {
    getHealth()
      .then((data) => setHealth(data))
      .catch(() => setHealth({ ok: false }));
  }, []);

  // Connect WebSocket whenever we join/create a room
  useEffect(() => {
    if (!room?.code) return undefined;
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const wsUrl = `${protocol}://${window.location.host}/ws/${room.code}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.room) setRoom(msg.room);
        if (msg.type === "turn_result") {
          setFeedback(msg);
          if (msg.accepted) {
            setConfettiKey((k) => k + 1);
            if (msg.announcement?.audio_base64) {
              playBase64Audio(msg.announcement.audio_base64);
            }
          }
        }
      } catch {
        // ignore malformed frames
      }
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [room?.code]);

  async function handleCreate() {
    setLobbyError("");
    if (!name.trim()) {
      setLobbyError("Pick a stage name first! 🎤");
      return;
    }
    setBusy(true);
    try {
      const res = await createRoom({
        host_name: name.trim(),
        language_code: language,
        avatar,
      });
      setMe(res.player);
      setRoom(res.room);
      setTypedLang(language);
    } catch (err) {
      setLobbyError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleJoin() {
    setLobbyError("");
    if (!name.trim()) {
      setLobbyError("Pick a stage name first! 🎤");
      return;
    }
    if (!joinCode.trim()) {
      setLobbyError("Enter your friend's 5-letter room code!");
      return;
    }
    setBusy(true);
    try {
      const res = await joinRoom(joinCode.trim().toUpperCase(), {
        player_name: name.trim(),
        language_code: language,
        avatar,
      });
      setMe(res.player);
      setRoom(res.room);
      setTypedLang(language);
    } catch (err) {
      setLobbyError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleAudioTurn(blob) {
    if (!room || !me) return;
    setBusy(true);
    try {
      const res = await submitAudioTurn(room.code, {
        player_id: me.id,
        language_code: "unknown",
        audioBlob: blob,
      });
      if (res.room) setRoom(res.room);
      setFeedback(res);
    } catch (err) {
      setFeedback({ accepted: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleTextSubmit(textOverride, langOverride) {
    if (!room || !me) return;
    const text = (textOverride ?? typedLyric).trim();
    if (!text) return;
    setBusy(true);
    try {
      const res = await submitTextTurn(room.code, {
        player_id: me.id,
        translit_text: text,
        language_code: langOverride || typedLang || "unknown",
      });
      if (res.room) setRoom(res.room);
      setFeedback(res);
      if (res.accepted) {
        setTypedLyric("");
        setConfettiKey((k) => k + 1);
      }
    } catch (err) {
      setFeedback({ accepted: false, message: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleSkip() {
    if (!room) return;
    setBusy(true);
    try {
      const res = await skipTurn(room.code);
      if (res.room) setRoom(res.room);
      setFeedback(res);
    } finally {
      setBusy(false);
    }
  }

  function copyRoomCode() {
    if (!room?.code) return;
    navigator.clipboard?.writeText(room.code).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  const isMock = health?.sarvam?.mock_mode ?? true;
  const isMyTurn = room && me && room.current_player_id === me.id;
  const targetScripts = room?.target_scripts ? Object.entries(room.target_scripts) : [];
  const lastAnnouncement =
    feedback?.announcement_text ||
    (room?.target_sound ? `Ab ${room.target_sound} se gaao!` : "Sing any song to kick it off!");

  return (
    <div className="app-shell">
      <Confetti burstKey={confettiKey} />

      <header className="topbar">
        <div className="brand">
          <div className="brand-badge">🎤</div>
          <div>
            <h1 className="brand-title">
              Antakshri<span> AI</span>
            </h1>
          </div>
        </div>

        <div className="status-pills">
          <span className={`pill ${isMock ? "pill--mock" : "pill--live"}`}>
            {isMock ? "🟡 DEMO MODE (NO CREDITS)" : "🟢 LIVE SARVAM SAARAS + BULBUL"}
          </span>
          {room && (
            <button type="button" className="pill pill--room" onClick={copyRoomCode}>
              {copied ? "✅ COPIED!" : `ROOM: ${room.code}`}
            </button>
          )}
        </div>
      </header>

      {!room ? (
        <main className="lobby">
          <div className="hero-tag">🎶 Powered by Sarvam Saaras • Bulbul • 105B</div>
          <h2 className="hero-title">
            Sing in <span className="accent">ANY</span> Indian language.
            <br />
            Match the <span className="accent">SOUND</span>!
          </h2>
          <p className="hero-sub">
            Punjabi ending in <strong>&ldquo;na&rdquo;</strong>? Next player sings Bengali starting
            with <strong>N</strong> (<em>&ldquo;nodi&rdquo;</em> ✅, <em>&ldquo;tumi&rdquo;</em> ❌).
            Real songs only. Zero repeats!
          </p>

          <section className="lobby-card">
            <label className="field-label">Pick your avatar</label>
            <div className="avatar-row">
              {AVATARS.map((em) => (
                <button
                  key={em}
                  type="button"
                  onClick={() => setAvatar(em)}
                  className={`avatar-btn ${avatar === em ? "avatar-btn--active" : ""}`}
                >
                  {em}
                </button>
              ))}
            </div>

            <div style={{ marginBottom: 18 }}>
              <label className="field-label" htmlFor="stage-name">
                Your stage name
              </label>
              <input
                id="stage-name"
                className="text-input"
                placeholder="e.g. DJ Harpreet, Melody Rina..."
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={24}
              />
            </div>

            <label className="field-label">Your language (for Bulbul announcements)</label>
            <div className="lang-grid">
              {LANGUAGES.map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => setLanguage(l.code)}
                  className={`lang-chip ${language === l.code ? "lang-chip--active" : ""}`}
                >
                  <span>{l.emoji}</span>
                  <span>{l.label}</span>
                </button>
              ))}
            </div>

            <div className="lobby-actions">
              <div className="action-box">
                <h3 style={{ fontSize: "1.15rem" }}>🎉 Host a New Jam Room</h3>
                <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--muted)" }}>
                  Create a room and share the 5-letter code with friends.
                </p>
                <button
                  type="button"
                  className="btn btn--mango"
                  onClick={handleCreate}
                  disabled={busy}
                >
                  Create Room →
                </button>
              </div>

              <div className="action-box">
                <h3 style={{ fontSize: "1.15rem" }}>🔑 Join a Friend&apos;s Room</h3>
                <input
                  className="text-input"
                  placeholder="Enter code (e.g. AB12C)"
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                  maxLength={6}
                />
                <button
                  type="button"
                  className="btn btn--pink"
                  onClick={handleJoin}
                  disabled={busy}
                >
                  Join Room →
                </button>
              </div>
            </div>

            {lobbyError && <div className="error-toast">{lobbyError}</div>}
          </section>
        </main>
      ) : (
        <main>
          <div className="players-strip">
            {room.players.map((p) => {
              const active = p.id === room.current_player_id;
              return (
                <div
                  key={p.id}
                  className={`player-pill ${active ? "player-pill--active" : ""}`}
                >
                  <span className="player-avatar">{p.avatar}</span>
                  <div>
                    <div className="player-name">
                      {p.name} {p.id === me?.id ? "(You)" : ""} {p.streak >= 2 ? "🔥" : ""}
                    </div>
                    <div className="player-meta">
                      {active ? "ON THE MIC" : p.language_label}
                    </div>
                  </div>
                  <span className="player-score">{p.score}</span>
                </div>
              );
            })}
          </div>

          <div className="stage-grid">
            <section className="card orb-card">
              <div className="turn-banner">
                {isMyTurn
                  ? "🎤 YOUR TURN — LIGHT IT UP!"
                  : `⏳ ${room.current_player_name || "Friend"}'s turn`}
              </div>

              <div
                key={room.target_sound || "free"}
                className={`sound-orb ${room.target_sound ? "" : "sound-orb--free"}`}
              >
                {room.target_sound || "ANY"}
              </div>

              {targetScripts.length > 0 && (
                <div className="script-hints">
                  {targetScripts.map(([code, ch]) => (
                    <span key={code} className="script-badge">
                      {ch}
                    </span>
                  ))}
                </div>
              )}

              <div className="bulbul-bubble">
                🔊 <span>Bulbul:</span> {lastAnnouncement}
              </div>

              {feedback && (
                <div
                  className={`feedback ${feedback.accepted ? "feedback--ok" : "feedback--bad"}`}
                  style={{ marginTop: 16, textAlign: "left" }}
                >
                  <div>
                    {feedback.accepted ? "🎉 " : "BUZZ! "}
                    {feedback.message}
                  </div>
                  {(feedback.first_word || feedback.last_word) && (
                    <div className="word-breakdown">
                      {feedback.first_word && (
                        <span className="word-tag">
                          Start: &ldquo;{feedback.first_word}&rdquo; →{" "}
                          {feedback.heard_first_sound || feedback.first_sound}
                        </span>
                      )}
                      {feedback.last_word && (
                        <span className="word-tag">
                          End: &ldquo;{feedback.last_word}&rdquo; →{" "}
                          {feedback.next_sound || room.target_sound}
                        </span>
                      )}
                      {feedback.language_label && (
                        <span className="word-tag">Lang: {feedback.language_label}</span>
                      )}
                    </div>
                  )}
                </div>
              )}

              <MicRecorder
                disabled={!isMyTurn}
                isBusy={busy}
                onAudioReady={handleAudioTurn}
              />

              <div className="divider">Or type transliterated lyrics / test a demo clip</div>

              <form
                className="lyrics-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  handleTextSubmit();
                }}
              >
                <input
                  className="text-input"
                  placeholder="e.g. mundian to bach ke rakhna"
                  value={typedLyric}
                  onChange={(e) => setTypedLyric(e.target.value)}
                  disabled={!isMyTurn || busy}
                />
                <button
                  type="submit"
                  className="btn btn--teal"
                  disabled={!isMyTurn || busy || !typedLyric.trim()}
                >
                  Check!
                </button>
                <button
                  type="button"
                  className="btn btn--ghost"
                  onClick={handleSkip}
                  disabled={busy}
                >
                  Pass Mic ⏭
                </button>
              </form>

              <div className="demo-grid">
                {DEMO_CLIPS.map((clip) => (
                  <button
                    key={clip.label}
                    type="button"
                    className="demo-chip"
                    disabled={!isMyTurn || busy}
                    onClick={() => handleTextSubmit(clip.text, clip.lang)}
                  >
                    <span>{clip.label}</span>
                    <span className="demo-badge">{clip.badge}</span>
                  </button>
                ))}
              </div>
            </section>

            <aside className="card">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 14,
                }}
              >
                <h3 style={{ fontSize: "1.3rem" }}>⛓ Song Chain</h3>
                <span className="pill pill--room" style={{ cursor: "default" }}>
                  {room.total_songs} sung
                </span>
              </div>

              {room.played_songs.length === 0 ? (
                <div className="empty-chain">
                  No songs yet!
                  <br />
                  Hit <strong>Tap to Sing!</strong> or click the Punjabi demo clip to start the
                  chain 🎵
                </div>
              ) : (
                <div className="chain-list">
                  {[...room.played_songs].reverse().map((s, idx) => (
                    <div key={`${s.round}-${idx}`} className="chain-item">
                      <div className="chain-top">
                        <span>
                          {s.player_avatar} {s.player_name}
                        </span>
                        <span className="lang-mini">{s.language_label}</span>
                      </div>
                      <p className="chain-lyric">
                        {s.song_title ? `🎵 ${s.song_title} — ` : ""}
                        &ldquo;{s.translit_text}&rdquo;
                      </p>
                      <div className="chain-flow">
                        <span className="sound-mini">{s.first_sound}</span>
                        <span>{s.first_word} … {s.last_word}</span>
                        <span>→</span>
                        <span className="sound-mini">{s.last_sound}</span>
                        <span style={{ marginLeft: "auto", color: "#059669" }}>+{s.points}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </aside>
          </div>
        </main>
      )}
    </div>
  );
}
