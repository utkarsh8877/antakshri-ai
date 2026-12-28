import React from "react";
import Avatar from "./Avatar.jsx";
import ThemeButton from "./ThemeButton.jsx";

// Two sounds, N and M, in every script the game speaks.
const LETTER_ROWS = [
  ["न", "ਨ", "ন", "ந", "న", "ન", "ನ", "ന", "ନ", "N"],
  ["म", "ਮ", "ম", "ம", "మ", "મ", "ಮ", "മ", "ମ", "M"],
];

export const MODES = {
  solo: { title: "Play solo", text: "You against Bulbul, the AI. First to 60 points wins.", avatars: ["🎤", "🐦"] },
  group: { title: "Create a room", text: "Get a link and share it with up to 9 friends.", avatars: ["🥁", "🎧", "🪩"] },
  join: { title: "Join a room", text: "Enter the code a friend sent you.", avatars: ["🎹"] },
};

export default function ChooseMode({ error, onChoose, onBack }) {
  return (
    <div className="choose">
      <div className="choose-letters" aria-hidden="true">
        {LETTER_ROWS.map((row, r) =>
          row.map((letter, i) => (
            <span key={`${r}-${letter}`} style={{ animationDelay: `${i * 0.22 + r * 0.6}s` }}>
              {letter}
            </span>
          ))
        )}
      </div>
      <header className="game-bar">
        <p className="wordmark">Antakshri AI</p>
        <div className="game-bar-actions">
          <ThemeButton />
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
