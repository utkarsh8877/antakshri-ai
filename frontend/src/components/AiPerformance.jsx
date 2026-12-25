import React from "react";

/** The AI's turn on stage: it announces its song, then the real clip plays. */
export default function AiPerformance({ performance, playing, onSkip }) {
  const { title, source, year, language_label, clip, clip_seconds } = performance;
  return (
    <div className="ai-stage" aria-live="polite">
      {clip ? (
        <img className="ai-art" src={clip.artwork} alt="" width="150" height="150" />
      ) : (
        <div className="ai-art ai-art--empty">🐦</div>
      )}
      <div className="ai-info">
        <span className="ai-status">{playing ? "🎶 Bulbul is singing" : "🐦 Bulbul's turn"}</span>
        <strong>{title}</strong>
        <span>
          {language_label} · {source}
          {year ? ` (${year})` : ""}
        </span>
        {playing && (
          <div className="ai-progress">
            <div style={{ animationDuration: `${clip_seconds}s` }} />
          </div>
        )}
        <div className="ai-actions">
          <button type="button" className="btn btn--ghost" onClick={onSkip}>
            Skip to my turn ⏭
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
