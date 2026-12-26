import React from "react";
import { AVATARS, LANGUAGES } from "../lib/languages.js";
import { PlayerIcon } from "./Icons.jsx";

const AVATAR_NAMES = ["Mic", "Drum", "Guitar", "Headphones", "Notes", "Disco ball", "Harmonium", "Flame", "Star", "Dhol"];

// The sound N in every script the game speaks. Hindi and Marathi share one.
const LETTERS = [
  { letter: "न", codes: ["hi-IN", "mr-IN"] },
  { letter: "ਨ", codes: ["pa-IN"] },
  { letter: "ন", codes: ["bn-IN"] },
  { letter: "ந", codes: ["ta-IN"] },
  { letter: "న", codes: ["te-IN"] },
  { letter: "ન", codes: ["gu-IN"] },
  { letter: "ನ", codes: ["kn-IN"] },
  { letter: "ന", codes: ["ml-IN"] },
  { letter: "ନ", codes: ["od-IN"] },
  { letter: "N", codes: ["en-IN"] },
];

export default function Lobby({
  name, setName, avatar, setAvatar, language, setLanguage, joinCode, setJoinCode,
  busy, isMock, error, onCreate, onJoin,
}) {
  return (
    <div className="lobby">
      <section className="poster">
        <p className="wordmark">Antakshri AI</p>
        <h1>Sing in any Indian language. Match the sound.</h1>

        <div className="letter-wall" aria-hidden="true">
          {LETTERS.map(({ letter, codes }) => (
            <span key={letter} className={codes.includes(language) ? "lit" : ""}>
              {letter}
            </span>
          ))}
        </div>

        <div className="example">
          <p>
            <small>A Punjabi song ends in</small>
            bach ke rakh<b>na</b>
          </p>
          <p>
            <small>so a Bengali one can start with</small>
            <b>no</b>di bhora dheu
          </p>
        </div>
      </section>

      <main className="entry">
        <div className="entry-inner">
          <div className="field">
            <label htmlFor="stage-name">Stage name</label>
            <input
              id="stage-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="What should we call you?"
              autoComplete="nickname"
              maxLength={24}
            />
          </div>

          <fieldset className="field">
            <legend>Your picture</legend>
            <div className="avatars">
              {AVATARS.map((em, i) => (
                <button
                  key={em}
                  type="button"
                  aria-label={AVATAR_NAMES[i]}
                  aria-pressed={avatar === em}
                  onClick={() => setAvatar(em)}
                >
                  <PlayerIcon avatar={em} />
                </button>
              ))}
            </div>
          </fieldset>

          <fieldset className="field">
            <legend>Your language</legend>
            <div className="languages">
              {LANGUAGES.map((l) => (
                <button key={l.code} type="button" aria-pressed={language === l.code} onClick={() => setLanguage(l.code)}>
                  <span lang={l.code.slice(0, 2)}>{l.native}</span>
                  {l.native !== l.label && <small>{l.label}</small>}
                </button>
              ))}
            </div>
            <p className="help">Bulbul, your host, will speak it. You can sing in any language.</p>
          </fieldset>

          {error && <p className="entry-error" role="alert">{error}</p>}

          <div className="entry-actions">
            <button type="button" className="btn btn--main" onClick={() => onCreate("solo")} disabled={busy}>
              Play solo
              <small>You against Bulbul</small>
            </button>
            <button type="button" className="btn" onClick={() => onCreate("group")} disabled={busy}>
              Host a room
              <small>Up to 10 friends</small>
            </button>
          </div>

          <form
            className="join"
            onSubmit={(e) => {
              e.preventDefault();
              onJoin();
            }}
          >
            <label htmlFor="room-code">Got a room code?</label>
            <input
              id="room-code"
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
              placeholder="AB12C"
              autoComplete="off"
              maxLength={5}
            />
            <button type="submit" className="btn" disabled={busy}>
              Join
            </button>
          </form>

          <p className="credit">
            {isMock ? "Demo mode: the mic is off and no credits are used." : "Listening, voice, translation and song checks by Sarvam AI."}
          </p>
        </div>
      </main>
    </div>
  );
}
