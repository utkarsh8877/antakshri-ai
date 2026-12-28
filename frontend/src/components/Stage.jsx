import React, { useState } from "react";
import { DEMO_CLIPS } from "../lib/languages.js";
import AiPerformance from "./AiPerformance.jsx";
import Avatar from "./Avatar.jsx";
import GameOver from "./GameOver.jsx";
import Handoff from "./Handoff.jsx";
import HintPanel from "./HintPanel.jsx";
import { RoomQr } from "./Invite.jsx";
import MicRecorder from "./MicRecorder.jsx";
import Replay from "./Replay.jsx";
import TurnTimer from "./TurnTimer.jsx";

const BUZZED = ["sound_match", "duplicate", "real_song"];

function Target({ room, me, feedback, onInvite, copied }) {
  const sound = room.target_sound;
  if (!sound) {
    // The QR code stays until the first song, so a whole group can scan it one after another.
    const gathering = room.mode === "group" && room.total_songs === 0;
    return gathering ? (
      <div className="target">
        <p>{room.players.length === 1 ? "Friends can scan this to join" : "Start with any song. Friends can still scan in."}</p>
        <div className="gather">
          <RoomQr code={room.code} />
          <button type="button" className="big-code" onClick={onInvite}>
            {room.code}
            <small>{copied ? "Link copied" : "Tap to send the link"}</small>
          </button>
        </div>
      </div>
    ) : (
      <div className="target">
        <p>Start with</p>
        <div className="target-any">any song</div>
      </div>
    );
  }
  // Each letter once (Hindi and Marathi share a script), with the player's own shown large.
  const scripts = room.target_scripts ?? {};
  const mine = scripts[me?.language_code];
  const others = [...new Set(Object.values(scripts))].filter((ch) => ch !== mine && ch !== sound);
  // Only a song that has just been sung hands its letter over, not one found after a refresh.
  const last = room.played_songs.at(-1);
  const handsOver =
    last?.last_word &&
    feedback?.accepted &&
    feedback.song_id === last.id &&
    !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return (
    <div className={`target ${handsOver ? "target--handoff" : ""}`} key={`${last?.id} ${sound}`}>
      {handsOver && <Handoff singer={last.player_name} word={last.last_word} sound={sound} />}
      <p>The next song starts with</p>
      <div className="target-letters">
        <span>{sound}</span>
        {mine && mine !== sound && <span className="mine">{mine}</span>}
      </div>
      <div className="target-others" aria-hidden="true">
        {others.map((ch) => (
          <span key={ch}>{ch}</span>
        ))}
      </div>
    </div>
  );
}

function Feedback({ feedback, byAi }) {
  const buzzed = BUZZED.includes(feedback.gate_failed);
  const starts = feedback.first_sound || feedback.heard_first_sound;
  const ends = feedback.next_sound || feedback.heard_last_sound;
  const language = feedback.language_label === "Auto" ? "" : ` ${feedback.language_label}`;
  return (
    <div className={`feedback ${buzzed ? "feedback--buzz" : feedback.accepted ? "feedback--old" : ""}`} role="status">
      <p>
        {buzzed && <strong>Buzz! </strong>}
        {buzzed ? feedback.message.replace(/^Nope! /, "") : feedback.message}
      </p>
      {feedback.first_word && !byAi && (
        <small>
          Heard{language}: “{feedback.transcript}”. Starts with {starts}, ends with {ends}.
        </small>
      )}
    </div>
  );
}

export default function Stage({
  room, me, performance, feedback, busy, singing, isMock, isMyTurn, aiIsThinking, canPass, copied,
  typedLyric, setTypedLyric,
  onSkipPerformance, onInvite, onRecordStart, onRecordStop, onAudio, onText, onPass, onRestart,
  onReact, onReplaysOff,
}) {
  const [listening, setListening] = useState(false);

  if (performance?.replay) {
    return (
      <main className="stage stage--away">
        <Replay
          replay={performance.replay}
          playing={performance.playing}
          skipLabel={room.winner ? "Skip to the result" : "Skip"}
          onSkip={onSkipPerformance}
          onReact={onReact}
          onTurnOff={onReplaysOff}
        />
      </main>
    );
  }

  if (performance) {
    return (
      <main className="stage stage--away">
        <AiPerformance
          performance={performance}
          playing={performance.playing}
          skipLabel={room.winner ? "Skip to the result" : room.mode === "solo" ? "Skip to my turn" : "Skip"}
          onSkip={onSkipPerformance}
        />
      </main>
    );
  }

  if (room.winner) return <GameOver {...{ room, me, busy, onRestart }} />;

  const turn = isMyTurn
    ? "Your turn"
    : aiIsThinking
    ? "Bulbul is finding a song"
    : `${room.current_player_name || "Your friend"} is on the mic`;
  const said = feedback?.announcement_text;

  return (
    <main className={`stage ${isMyTurn ? "stage--mine" : "stage--away"}`}>
      <div className="stage-top">
        <h2>{turn}</h2>
        {/* The clock is paused while someone sings, while their song is checked, and during a hint. */}
        {!singing && !busy && !room.singing && !listening && <TurnTimer room={room} />}
      </div>

      <Target {...{ room, me, feedback, onInvite, copied }} />

      <div className="stage-news">
        {said && room.target_sound && (
          <p className="said">
            <Avatar avatar="🐦" />
            {said}
          </p>
        )}
        {feedback && <Feedback feedback={feedback} byAi={room.players.find((p) => p.id === feedback.player_id)?.is_ai} />}
      </div>

      {aiIsThinking ? (
        <div className="thinking" aria-hidden="true">
          <Avatar avatar="🐦" />
          <span /><span /><span />
        </div>
      ) : <div className="controls">
        {isMyTurn && <HintPanel room={room} disabled={busy || singing} onListening={setListening} />}
        <MicRecorder
          disabled={!isMyTurn}
          isBusy={busy}
          shared={room.players.filter((p) => !p.is_ai).length > 1}
          onStart={onRecordStart}
          onStop={onRecordStop}
          onAudioReady={onAudio}
        />
        {canPass && (
          <button type="button" className="side-btn side-btn--pass" onClick={onPass} disabled={busy || singing}>
            {isMyTurn ? "Pass" : "Pass for them"}
            <small>{room.mode === "solo" ? "Bulbul gets the points" : "Skip this turn"}</small>
          </button>
        )}
      </div>}

      {isMyTurn && <details className="typing">
        <summary>Can&apos;t sing right now? Type a line</summary>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onText();
          }}
        >
          <input
            id="typed-line"
            aria-label="Song line in English letters"
            placeholder="mundian to bach ke rakhna"
            value={typedLyric}
            onChange={(e) => setTypedLyric(e.target.value)}
            disabled={!isMyTurn || busy}
          />
          <button type="submit" className="btn" disabled={!isMyTurn || busy || !typedLyric.trim()}>
            Check
          </button>
        </form>
        {isMock && (
          <div className="demos">
            {DEMO_CLIPS.map((clip) => (
              <button key={clip.label} type="button" disabled={!isMyTurn || busy} onClick={() => onText(clip.text, clip.lang)}>
                {clip.label}
              </button>
            ))}
          </div>
        )}
      </details>}
    </main>
  );
}
