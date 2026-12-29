import React, { useEffect, useState } from "react";
import ChooseMode from "./components/ChooseMode.jsx";
import Confetti from "./components/Confetti.jsx";
import { beforeReveal } from "./components/Guess.jsx";
import Home from "./components/Home.jsx";
import InviteDialog from "./components/Invite.jsx";
import Lobby from "./components/Lobby.jsx";
import PlayerSetup from "./components/PlayerSetup.jsx";
import { FloatingReactions } from "./components/Replay.jsx";
import Scoreboard from "./components/Scoreboard.jsx";
import SongChain from "./components/SongChain.jsx";
import Stage from "./components/Stage.jsx";
import ThemeButton from "./components/ThemeButton.jsx";
import {
  createRoom,
  getHealth,
  joinRoom,
  leaveRoom,
  markRecording,
  restartGame,
  resumeRoom,
  sendGuess,
  sendReaction,
  setToken,
  skipTurn,
  startGame,
  submitAudioTurn,
  submitTextTurn,
} from "./lib/api.js";
import { playInOrder, recording, stopAudio, unlockAudio, voice } from "./lib/audio.js";
import { invitedCode, sendInvite } from "./lib/invite.js";
import { replaysOn, saveReplays } from "./lib/replays.js";
import { clearSession, loadSession, saveSession } from "./lib/session.js";
import { AVATARS } from "./lib/languages.js";
import { useCountdown } from "./lib/useCountdown.js";
import { useScreen } from "./lib/useScreen.js";

export default function App() {
  const { screen, go, replace } = useScreen();
  const [health, setHealth] = useState(null);
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState(AVATARS[0]);
  const [language, setLanguage] = useState("hi-IN");
  const [level, setLevel] = useState("medium");
  const [joinCode, setJoinCode] = useState(invitedCode);
  const [lobbyError, setLobbyError] = useState("");
  const [busy, setBusy] = useState(false);

  const [room, setRoomState] = useState(null);
  const [me, setMe] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [confettiKey, setConfettiKey] = useState(0);
  const [copied, setCopied] = useState(false);
  const [inviting, setInviting] = useState(false);

  const [reactions, setReactions] = useState([]);
  const [hearFriends, setHearFriends] = useState(replaysOn);

  // The song on stage: the AI's { ...performance, playing }, or a friend's { replay, playing }
  const [performance, setPerformance] = useState(null);

  const [typedLyric, setTypedLyric] = useState("");
  const [singing, setSinging] = useState(false);
  const [guess, setGuess] = useState(null); // mine, which only counts while room.guessed has me
  const [checking, setChecking] = useState(false); // someone's recording is being checked

  const countdown = useCountdown(room?.startsAt); // null until the host starts, 0 once the game is on

  // Note when the turn ends as soon as the news arrives, because the clock may only be
  // shown later, after the AI's song.
  function setRoom(next) {
    setRoomState(
      next && {
        ...next,
        endsAt: next.seconds_left == null ? null : Date.now() + next.seconds_left * 1000,
        startsAt: next.starts_in ? Date.now() + next.starts_in * 1000 : next.starts_in,
      }
    );
  }

  // An error belongs to the screen it happened on.
  useEffect(() => setLobbyError(""), [screen]);

  // A game starts at the top, even if the phone's keyboard had pushed the page up.
  // The braces matter: Chrome's scrollTo returns a promise, which React would call as a cleanup.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [room?.code]);

  useEffect(() => {
    getHealth()
      .then((data) => setHealth(data))
      .catch(() => setHealth({ ok: false }));
  }, []);

  // An invite opened in a tab that already has the game
  useEffect(() => {
    const onHashChange = () => invitedCode() && setJoinCode(invitedCode());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  // Return to the same room after a page refresh, unless the link is for another room
  useEffect(() => {
    const saved = loadSession();
    if (!saved || (invitedCode() && invitedCode() !== saved.code)) return;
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
        if (msg.room || msg.type === "checking") setChecking(msg.type === "checking");
        if (msg.type === "singing") skipPerformance(); // or the singer's mic hears this phone
        if (msg.type === "reaction") floatReaction(msg);
        if (msg.type === "turn_result") {
          setFeedback(msg);
          const singer = msg.room?.players.find((p) => p.id === msg.player_id);
          if (msg.accepted && singer && !singer.is_ai) setConfettiKey((k) => k + 1);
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
    // Not your own singing, and not if this phone has turned replays off.
    const replay = msg.player_id !== me?.id && replaysOn() && msg.replay && {
      ...msg.replay,
      singerId: msg.player_id,
      name: msg.player_name,
      avatar: msg.player_avatar,
      line: msg.song_title || `“${msg.transcript}”`,
      guesses: msg.guesses ?? [],
    };
    const onStart = () => setPerformance((p) => p && { ...p, playing: true });
    setPerformance(replay ? { replay, playing: false } : act ? { ...act, playing: false } : null);
    const finished = await playInOrder([
      replay && { src: recording(replay), seconds: replay.seconds + 0.5, onStart },
      replay && { step: () => setPerformance(null) },
      act && voice(act.intro),
      act?.clip && {
        src: act.clip.url,
        seconds: act.clip_seconds,
        onStart,
      },
      voice(announcement),
    ]);
    if (finished) setPerformance(null);
  }

  function skipPerformance() {
    stopAudio();
    setPerformance(null);
  }

  function floatReaction({ emoji, name }) {
    const id = Math.random();
    setReactions((all) => [...all.slice(-30), { id, emoji, name, left: 8 + Math.random() * 76 }]);
    setTimeout(() => setReactions((all) => all.filter((r) => r.id !== id)), 2600);
  }

  function chooseReplays(on) {
    saveReplays(on);
    setHearFriends(on);
    if (!on) skipPerformance();
  }

  function enterRoom(res) {
    setToken(res.token);
    saveSession(res.room.code, res.token);
    setMe(res.player);
    setGuess(res.guess);
    setChecking(false);
    setRoom(res.room);
    setFeedback(null);
    replace("play"); // where leaving the game leads
  }

  function exitRoom(message = "") {
    skipPerformance();
    setToken(null);
    clearSession();
    setRoom(null);
    setMe(null);
    setInviting(false);
    setLobbyError(message);
  }

  async function enter(action) {
    setLobbyError("");
    if (!name.trim()) {
      setLobbyError("Enter your name first.");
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
    enter(() => createRoom({ host_name: name.trim(), language_code: language, avatar, mode, level }));

  function handleJoin() {
    if (!joinCode.trim()) {
      setLobbyError("Enter your friend's 5-letter room code.");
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
      if (["audio", "turn", "busy", "finished"].includes(res.gate_failed)) {
        setFeedback(res);
        if (res.room) setRoom(res.room); // the clock has started again
      }
      return res;
    } catch (err) {
      setFeedback({ accepted: false, message: err.message });
      return null;
    } finally {
      setBusy(false);
    }
  }

  const handleAudioTurn = (blob, seconds) => act(() => submitAudioTurn(room.code, blob, seconds));
  const handleSkip = () => act(() => skipTurn(room.code));
  const handleRestart = () => act(() => restartGame(room.code));

  function handleStart() {
    setFeedback(null);
    act(() => startGame(room.code));
  }

  async function handleTextSubmit(textOverride, lang) {
    const text = (textOverride ?? typedLyric).trim();
    if (!text) return;
    const res = await act(() => submitTextTurn(room.code, text, lang));
    if (res?.accepted) setTypedLyric("");
  }

  async function handleGuess(song) {
    const res = await sendGuess(room.code, song);
    if (res.ok) setGuess(res.guess);
    return res;
  }

  async function handleLeave() {
    await leaveRoom(room.code).catch(() => {});
    exitRoom();
  }

  async function invite() {
    if (!(await sendInvite(room.code))) return;
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  const isMyTurn = room && me && room.current_player_id === me.id && !room.winner && !performance;
  const aiIsThinking = !performance && room?.players.find((p) => p.id === room.current_player_id)?.is_ai;
  const singerId = performance && (performance.replay?.singerId ?? room?.players.find((p) => p.is_ai)?.id);
  const host = room?.players.find((p) => !p.is_ai);
  const isHost = Boolean(me) && host?.id === me.id;
  // The host can also pass for a friend who has gone quiet.
  const canPass = isMyTurn || (isHost && room.mode === "group" && !room.winner && !performance);
  // While friends listen, nothing on the page may give away whose guess was right.
  const unheard = performance?.replay?.guesses;
  const shownRoom = room && unheard?.length ? beforeReveal(room, unheard) : room;
  const isMock = health?.sarvam?.mock_mode ?? false;

  if (!room) {
    if (screen === "home") return <Home onPlay={() => go("play")} />;
    if (screen === "play") {
      return <ChooseMode error={lobbyError} onChoose={go} onBack={() => go("home")} />;
    }
    return (
      <PlayerSetup
        mode={screen}
        {...{ name, setName, avatar, setAvatar, language, setLanguage, level, setLevel, joinCode, setJoinCode }}
        {...{ busy, isMock }}
        error={lobbyError}
        onStart={() => (screen === "join" ? handleJoin() : handleCreate(screen))}
        onBack={() => go("play")}
      />
    );
  }

  return (
    <div className="game">
      <Confetti burstKey={confettiKey} />
      <FloatingReactions reactions={reactions} />
      {inviting && <InviteDialog code={room.code} copied={copied} onSend={invite} onClose={() => setInviting(false)} />}

      <header className="game-bar">
        <h1 className="wordmark">Antakshri AI</h1>
        {isMock && <span className="demo-note">Demo mode</span>}
        <div className="game-bar-actions">
          <ThemeButton />
          {room.mode === "group" && (
            <button type="button" className="code-btn" onClick={() => setInviting(true)}>
              Invite <b>{room.code}</b>
            </button>
          )}
          <button type="button" className="link-btn" onClick={handleLeave}>
            Leave
          </button>
        </div>
      </header>

      <Scoreboard room={shownRoom} me={me} singerId={singerId} hostId={countdown === 0 ? null : host.id} />

      {countdown !== 0 ? (
        <Lobby
          {...{ room, host, isHost, busy, copied }}
          count={countdown}
          error={feedback?.message}
          onInvite={invite}
          onStart={handleStart}
        />
      ) : (
        <Stage
          {...{ room, me, performance, feedback, busy, singing, isMock, isMyTurn, aiIsThinking, canPass }}
          {...{ typedLyric, setTypedLyric, guess, checking }}
          sameRoom={!hearFriends}
          onGuess={handleGuess}
          onSkipPerformance={skipPerformance}
          onRecordStart={() => {
            stopAudio(); // so the mic never hears Bulbul
            setSinging(true);
            return markRecording(room.code).catch(() => {}); // done once every phone is told to go quiet
          }}
          onRecordStop={() => setSinging(false)}
          onAudio={handleAudioTurn}
          onText={handleTextSubmit}
          onPass={handleSkip}
          onRestart={handleRestart}
          onReact={(emoji) => sendReaction(room.code, emoji).catch(() => {})}
          onReplaysOff={() => chooseReplays(false)}
        />
      )}

      <SongChain
        room={shownRoom}
        me={me}
        replaysOff={room.mode === "group" && !hearFriends}
        onReplaysOn={() => chooseReplays(true)}
      />
    </div>
  );
}
