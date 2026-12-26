import React from "react";
import { PlayerIcon } from "./Icons.jsx";

/** The AI's turn on stage: it announces its song, then the real clip plays. */
export default function AiPerformance({ performance, playing, onSkip }) {
  const { title, source, year, language_label, clip, clip_seconds } = performance;
  return (
    <div className="act" aria-live="polite">
      {clip ? (
        <img src={clip.artwork} alt="" width="300" height="300" />
      ) : (
        <div className="act-noart">
          <PlayerIcon avatar="🐦" />
        </div>
      )}
      <div className="act-info">
        <p>{playing ? "Bulbul is singing" : "Bulbul's turn"}</p>
        <h2>{title}</h2>
        <p>
          {language_label}, {source}
          {year ? ` (${year})` : ""}
        </p>
        <div className="act-progress">
          {playing && <div style={{ animationDuration: `${clip_seconds}s` }} />}
        </div>
        <div className="act-actions">
          <button type="button" className="btn" onClick={onSkip}>
            Skip to my turn
          </button>
          {clip && (
            <a href={clip.link} target="_blank" rel="noreferrer">
              Full song on Apple Music
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
