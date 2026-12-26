import React, { useEffect, useState } from "react";
import AiPerformance from "./components/AiPerformance.jsx";
import Confetti from "./components/Confetti.jsx";
import HintPanel from "./components/HintPanel.jsx";
import MicRecorder from "./components/MicRecorder.jsx";
import TurnTimer from "./components/TurnTimer.jsx";
import {
  createRoom,
  getHealth,
  joinRoom,
  leaveRoom,
  markRecording,
  restartGame,
  resumeRoom,
  setToken,
  skipTurn,
  submitAudioTurn,
  submitTextTurn,
} from "./lib/api.js";
import { playInOrder, stopAudio, unlockAudio, voice } from "./lib/audio.js";
import { clearSession, loadSession, saveSession } from "./lib/session.js";
import { AVATARS, DEMO_CLIPS, LANGUAGES } from "./lib/languages.js";

export default function App() {
  const [health, setHealth] = useState(null);
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState(AVATARS[0]);
  const [language, setLanguage] = useState("hi-IN");
  const [joinCode, setJoinCode] = useState("");
  const [lobbyError, setLobbyError] = useState("");
  const [busy, setBusy] = useState(false);

  const [room, setRoomState] = useState(null);
  const [me, setMe] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [confettiKey, setConfettiKey] = useState(0);
  const [copied, setCopied] = useState(false);

  // The AI's song while it is being performed: { ...performance, playing }
  const [performance, setPerformance] = useState(null);

  const [typedLyric, setTypedLyric] = useState("");
  const [singing, setSinging] = useState(false);

  // Note when the turn ends as soon as the news arrives, because the clock may only be
  // shown later, after the AI's song.
  function setRoom(next) {
    setRoomState(
      next && {
        ...next,
        endsAt: next.seconds_left == null ? null : Date.now() + next.seconds_left * 1000,
      }
    );
  }

  useEffect(() => {
    getHealth()
      .then((data) => setHealth(data))
      .catch(() => setHealth({ ok: false }));
  }, []);

  // Return to the same room after a page refresh
  useEffect(() => {
    const saved = loadSession();
    if (!saved) return;
    setToken(saved.token);
    resumeRoom(saved.code)
      .then(enterRoom)
      .catch(() => {
        setToken(null);
        clearSession();
      });
  }, []);

  // Live updates, reconnecting if the network drops
  useEffect(() => {
    if (!room?.code) return undefined;
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    let ws;
    let retry;
    let closed = false;

    function connect() {
      ws = new WebSocket(`${protocol}://${window.location.host}/ws/${room.code}`);
      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.room) setRoom(msg.room);
        if (msg.type === "turn_result") {
          setFeedback(msg);
          if (msg.accepted) setConfettiKey((k) => k + 1);
          perform(msg);
        }
      };
      ws.onclose = () => {
        if (closed) return;
        retry = setTimeout(async () => {
          try {
            await resumeRoom(room.code);
          } catch (err) {
            if (closed) return;
            if (err.status === 404 || err.status === 403) {
              exitRoom("That room has ended. Start a new one!");
              return;
            }
          }
          if (!closed) connect();
        }, 1500);
      };
    }

    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      ws.close();
    };
  }, [room?.code]);

  async function perform(msg) {
    const { performance: act, announcement } = msg;
    setPerformance(act ? { ...act, playing: false } : null);
    const finished = await playInOrder([
      act && voice(act.intro),
      act?.clip && {
        src: act.clip.url,
        seconds: act.clip_seconds,
        onStart: () => setPerformance((p) => p && { ...p, playing: true }),
      },
      voice(announcement),
    ]);
    if (finished) setPerformance(null);
  }

  function skipPerformance() {
    stopAudio();
    setPerformance(null);
  }

  function enterRoom(res) {
    setToken(res.token);
    saveSession(res.room.code, res.token);
    setMe(res.player);
    setRoom(res.room);
    setFeedback(null);
  }

  function exitRoom(message = "") {
    skipPerformance();
    setToken(null);
    clearSession();
    setRoom(null);
    setMe(null);
    setLobbyError(message);
  }

  async function enter(action) {
    setLobbyError("");
    if (!name.trim()) {
      setLobbyError("Pick a stage name first! 🎤");
      return;
    }
    unlockAudio();
    setBusy(true);
    try {
      enterRoom(await action());
    } catch (err) {
      setLobbyError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const handleCreate = (mode) =>
    enter(() => createRoom({ host_name: name.trim(), language_code: language, avatar, mode }));

  function handleJoin() {
    if (!joinCode.trim()) {
      setLobbyError("Enter your friend's 5-letter room code!");
      return;
    }
    enter(() =>
      joinRoom(joinCode.trim().toUpperCase(), {
        player_name: name.trim(),
        language_code: language,
        avatar,
      })
    );
  }

  // Everyone hears about turns over the socket. The reply only matters here when the
  // turn never reached the room, such as a failed recording.
  async function act(action) {
    setBusy(true);
    try {
      const res = await action();
      if (["audio", "turn", "busy", "finished"].includes(res.gate_failed)) setFeedback(res);
      return res;
    } catch (err) {
      setFeedback({ accepted: false, message: err.message });
      return null;
    } finally {
      setBusy(false);
    }
  }

  const handleAudioTurn = (blob) => act(() => submitAudioTurn(room.code, blob));
  const handleSkip = () => act(() => skipTurn(room.code));
  const handleRestart = () => act(() => restartGame(room.code));

  async function handleTextSubmit(textOverride, lang) {
    const text = (textOverride ?? typedLyric).trim();
    if (!text) return;
    const res = await act(() => submitTextTurn(room.code, text, lang));
    if (res?.accepted) setTypedLyric("");
  }

  async function handleLeave() {
    await leaveRoom(room.code).catch(() => {});
    exitRoom();
  }

  function copyRoomCode() {
    if (!room?.code) return;
    navigator.clipboard?.writeText(room.code).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  const isMock = health?.sarvam?.mock_mode ?? true;
  const isMyTurn = room && me && room.current_player_id === me.id && !room.winner && !performance;
  const aiIsThinking = !performance && room?.players.find((p) => p.id === room.current_player_id)?.is_ai;
  const isHost = room && me && room.players.find((p) => !p.is_ai)?.id === me.id;
  // The host can also pass for a friend who has gone quiet.
  const canPass = isMyTurn || (isHost && room.mode === "group" && !room.winner && !performance);
  const lastSong = room?.played_songs[room.played_songs.length - 1];
  const songCard = lastSong?.about[me?.language_code] || lastSong?.about["en-IN"];
  // Each letter once (Hindi and Marathi share a script), with the player's own first.
  const myScript = room?.target_scripts?.[me?.language_code];
  const targetScripts = [...new Set([myScript, ...Object.values(room?.target_scripts ?? {})])].filter(Boolean);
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
          {room && (
            <button type="button" className="pill pill--room" onClick={handleLeave}>
              LEAVE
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
            Start with the last sound of the previous song. Real songs only. Zero repeats!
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
                <h3 style={{ fontSize: "1.15rem" }}>🐦 Play with the AI</h3>
                <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--muted)" }}>
                  You sing, it answers in your language. First to 60 points wins.
                </p>
                <button
                  type="button"
                  className="btn btn--teal"
                  onClick={() => handleCreate("solo")}
                  disabled={busy}
                >
                  Play Solo →
                </button>
              </div>

              <div className="action-box">
                <h3 style={{ fontSize: "1.15rem" }}>🎉 Host a New Jam Room</h3>
                <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--muted)" }}>
                  Create a room and share the 5-letter code with friends.
                </p>
                <button
                  type="button"
                  className="btn btn--mango"
                  onClick={() => handleCreate("group")}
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
              const active = performance ? p.is_ai : p.id === room.current_player_id;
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
                {performance
                  ? "🐦 BULBUL'S TURN"
                  : aiIsThinking
                  ? `🐦 Bulbul is finding a song from ${room.target_sound}...`
                  : room.winner
                  ? `🏆 ${room.winner.name} WINS!`
                  : isMyTurn
                  ? "🎤 YOUR TURN — LIGHT IT UP!"
                  : `⏳ ${room.current_player_name || "Friend"}'s turn`}
              </div>

              {!performance && <TurnTimer room={room} />}

              {performance ? (
                <AiPerformance performance={performance} playing={performance.playing} onSkip={skipPerformance} />
              ) : (
              <div
                key={room.target_sound || "free"}
                className={`sound-orb ${room.target_sound ? "" : "sound-orb--free"}`}
              >
                {room.target_sound || "ANY"}
              </div>
              )}

              {!performance && targetScripts.length > 0 && (
                <div className="script-hints">
                  {targetScripts.map((ch) => (
                    <span key={ch} className={`script-badge ${ch === myScript ? "script-badge--mine" : ""}`}>
                      {ch}
                    </span>
                  ))}
                </div>
              )}

              {!performance && (
                <div className="bulbul-bubble">
                  🔊 <span>Bulbul:</span> {lastAnnouncement}
                </div>
              )}

              {feedback && !performance && (
                <div
                  className={`feedback ${feedback.accepted ? "feedback--ok" : "feedback--bad"}`}
                  style={{ marginTop: 16, textAlign: "left" }}
                >
                  <div>
                    {feedback.accepted ? "🎉 " : ["sound_match", "duplicate", "real_song"].includes(feedback.gate_failed) ? "BUZZ! " : ""}
                    {feedback.message}
                  </div>
                  {(feedback.first_word || feedback.last_word) && (
                    <div className="word-breakdown">
                      {feedback.first_word && (
                        <span className="word-tag">
                          Start: &ldquo;{feedback.first_word}&rdquo; →{" "}
                          {feedback.first_sound || feedback.heard_first_sound}
                        </span>
                      )}
                      {feedback.last_word && (
                        <span className="word-tag">
                          End: &ldquo;{feedback.last_word}&rdquo; →{" "}
                          {feedback.next_sound || feedback.heard_last_sound}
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
                onStart={() => {
                  stopAudio(); // so the mic never hears Bulbul
                  setSinging(true);
                  markRecording(room.code).catch(() => {});
                }}
                onStop={() => setSinging(false)}
                onAudioReady={handleAudioTurn}
              />

              {room.winner && !performance ? (
                <button type="button" className="btn btn--mango" onClick={handleRestart} disabled={busy}>
                  Play again 🔁
                </button>
              ) : (
                <div className="turn-help">
                  {isMyTurn && <HintPanel room={room} disabled={busy} />}
                  {canPass && (
                    <button type="button" className="btn btn--ghost" onClick={handleSkip} disabled={busy || singing}>
                      Pass Mic ⏭
                    </button>
                  )}
                </div>
              )}

              <details className="type-instead" open={isMock}>
                <summary>Can&apos;t sing right now? Type it</summary>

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
              </form>

              {isMock && <div className="demo-grid">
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
              </div>}
              </details>
            </section>

            <aside className="card">
              {songCard && (
                <div className="song-card">
                  <strong>What did they just sing?</strong>
                  <p>{songCard}</p>
                </div>
              )}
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
                  {[...room.played_songs].reverse().map((s) => (
                    <div key={s.id} className="chain-item">
                      <div className="chain-top">
                        <span>
                          {s.player_avatar} {s.player_name}
                        </span>
                        <span className="lang-mini">{s.language_label}</span>
                      </div>
                      <p className="chain-lyric">
                        {s.song_title ? `🎵 ${s.song_title}` : <>&ldquo;{s.translit_text}&rdquo;</>}
                        {s.unverified ? " (not checked)" : ""}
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
