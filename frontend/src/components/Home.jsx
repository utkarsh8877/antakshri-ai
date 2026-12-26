import React from "react";
import { useInstall } from "../lib/install.js";

// The sound N in every script the game speaks. They light up one after another.
const LETTERS = ["न", "ਨ", "ন", "ந", "న", "ન", "ನ", "ന", "ନ", "N"];

export default function Home({ onPlay }) {
  const { install, showSafariSteps } = useInstall();
  return (
    <main className="home">
      <header className="home-bar">
        <p className="wordmark">Antakshri AI</p>
        {install && (
          <button type="button" className="btn" onClick={install}>
            Install app
          </button>
        )}
        {showSafariSteps && <p>Keep it in your Dock: File, then Add to Dock</p>}
      </header>
      <div className="home-lead">
        <h1 tabIndex={-1}>Sing in any Indian language. Match the sound.</h1>
        <div>
          <p>Your song starts with the sound the last one ended on, in whichever language you like.</p>
          <button type="button" className="btn btn--gold" onClick={onPlay}>
            Play antakshri
          </button>
        </div>
      </div>
      <div className="letter-wall" aria-hidden="true">
        {LETTERS.map((letter, i) => (
          <span key={letter} style={{ animationDelay: `${i * 0.7}s` }}>
            {letter}
          </span>
        ))}
      </div>
      <p className="home-credit">Listening, voice, translation and song checks by Sarvam AI</p>
    </main>
  );
}
