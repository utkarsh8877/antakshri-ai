import React from "react";
import Avatar from "./Avatar.jsx";

export const MODES = {
  solo: { title: "Play solo", text: "You against Bulbul, the AI. It answers with real songs.", avatars: ["🎤", "🐦"] },
  group: { title: "Create a room", text: "Get a code and share it with up to 9 friends.", avatars: ["🥁", "🎧", "🪩"] },
  join: { title: "Join a room", text: "Enter the code a friend sent you.", avatars: ["🎹"] },
};

export default function ChooseMode({ error, onChoose, onBack }) {
  return (
    <div className="choose">
      <header className="game-bar">
        <p className="wordmark">Antakshri AI</p>
        <div className="game-bar-actions">
          <button type="button" className="link-btn" onClick={onBack}>
            Back
          </button>
        </div>
      </header>
      {error && <p className="entry-error" role="alert">{error}</p>}
      <main>
        <h1 tabIndex={-1}>How do you want to play?</h1>
        <div className="modes">
          {Object.entries(MODES).map(([mode, { title, text, avatars }]) => (
            <button
              key={mode}
              type="button"
              className={`mode mode--${mode}`}
              style={{ viewTransitionName: `mode-${mode}` }}
              onClick={() => onChoose(mode)}
            >
              <span className="mode-people">
                {avatars.map((a) => (
                  <Avatar key={a} avatar={a} />
                ))}
              </span>
              <strong>{title}</strong>
              <span>{text}</span>
            </button>
          ))}
        </div>
      </main>
    </div>
  );
}
