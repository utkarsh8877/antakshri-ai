import React from "react";
import Avatar from "./Avatar.jsx";
import { GuessList } from "./Guess.jsx";

const REACTIONS = [["👏", "Clap"], ["😂", "Laugh"], ["🔥", "Fire"], ["❤️", "Love"]]; // main.py accepts the same four

/** A friend's turn on stage: their own recording plays, and everyone can react. */
export default function Replay({ replay, playing, skipLabel, onSkip, onReact, onTurnOff }) {
  return (
    <div className="act replay">
      <Avatar avatar={replay.avatar} />
      <div className="act-info">
        <p>{replay.name} is singing</p>
        {/* With guesses in, the title waits until everyone has listened. */}
        {replay.guesses.length ? <GuessList guesses={replay.guesses} /> : <h2>{replay.line}</h2>}
        <div className="act-progress">
          {playing && <div style={{ animationDuration: `${replay.seconds}s` }} />}
        </div>
        <div className="reactions">
          {REACTIONS.map(([emoji, label]) => (
            <button key={emoji} type="button" aria-label={label} onClick={() => onReact(emoji)}>
              {emoji}
            </button>
          ))}
        </div>
        <div className="act-actions">
          <button type="button" className="btn" onClick={onSkip}>
            {skipLabel}
          </button>
          <button type="button" className="replay-off" onClick={onTurnOff}>
            In the same room? Stop replays
          </button>
        </div>
      </div>
    </div>
  );
}

/** Reactions floating up everyone's screen. */
export function FloatingReactions({ reactions }) {
  return (
    <div className="floats" aria-hidden="true">
      {reactions.map((r) => (
        <span key={r.id} style={{ left: `${r.left}%` }}>
          {r.emoji}
          <small>{r.name}</small>
        </span>
      ))}
    </div>
  );
}
