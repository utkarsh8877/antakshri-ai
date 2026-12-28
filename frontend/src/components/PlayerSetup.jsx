import React from "react";
import { AVATARS, LANGUAGES } from "../lib/languages.js";
import Avatar, { PORTRAITS } from "./Avatar.jsx";
import { MODES } from "./ChooseMode.jsx";

const LEVELS = [
  ["easy", "Easy", "90 seconds", "Bulbul forgets songs"],
  ["medium", "Medium", "60 seconds", "Bulbul rarely gets stuck"],
  ["hard", "Hard", "40 seconds", "Bulbul scores streaks too"],
];

const START = { solo: "Start singing", group: "Create room", join: "Join room" };

export default function PlayerSetup({
  mode, name, setName, avatar, setAvatar, language, setLanguage, level, setLevel, joinCode, setJoinCode,
  busy, isMock, error, onStart, onBack,
}) {
  return (
    <main className="setup">
      <section className={`setup-side mode--${mode}`} style={{ viewTransitionName: `mode-${mode}` }}>
        <button type="button" className="back" onClick={onBack}>
          Back
        </button>
        <h1 tabIndex={-1}>{MODES[mode].title}</h1>
        <div className="setup-you">
          <Avatar avatar={avatar} />
          <strong>{name.trim() || "Your name"}</strong>
        </div>
        {mode === "solo" && (
          <p className="setup-rule">Every song scores 10. If you pass or run out of time, Bulbul sings and takes the points.</p>
        )}
      </section>

      <form
        className="setup-form"
        onSubmit={(e) => {
          e.preventDefault();
          onStart();
        }}
      >
        <div className="setup-names">
          {mode === "join" && (
            <div className="field">
              <label htmlFor="room-code">Room code</label>
              <input
                id="room-code"
                className="code-input"
                value={joinCode}
                onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
                placeholder="AB12C"
                autoComplete="off"
                maxLength={5}
              />
            </div>
          )}
          <div className="field">
            <label htmlFor="stage-name">Your name</label>
            <input
              id="stage-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={mode === "join" ? "Nickname" : "What should we call you?"} // the join box is narrow
              autoComplete="nickname"
              maxLength={24}
            />
          </div>
        </div>

        <fieldset className="field">
          <legend>Your picture</legend>
          <div className="avatars">
            {AVATARS.map((em) => (
              <button
                key={em}
                type="button"
                aria-label={PORTRAITS[em].label}
                aria-pressed={avatar === em}
                onClick={() => setAvatar(em)}
              >
                <Avatar avatar={em} />
              </button>
            ))}
          </div>
        </fieldset>

        <fieldset className="field">
          <legend>Language Bulbul speaks to you</legend>
          <div className="languages">
            {LANGUAGES.map((l) => (
              <button key={l.code} type="button" aria-pressed={language === l.code} onClick={() => setLanguage(l.code)}>
                <span lang={l.code.slice(0, 2)}>{l.native}</span>
                {l.native !== l.label && <small>{l.label}</small>}
              </button>
            ))}
          </div>
          <p className="help">You can still sing in any language.</p>
        </fieldset>

        {mode === "solo" && (
          <fieldset className="field">
            <legend>How tough is Bulbul?</legend>
            <div className="languages levels">
              {LEVELS.map(([id, label, time, note]) => (
                <button key={id} type="button" aria-pressed={level === id} onClick={() => setLevel(id)}>
                  {label}
                  <small>{time}</small>
                  <small>{note}</small>
                </button>
              ))}
            </div>
          </fieldset>
        )}

        {error && <p className="entry-error" role="alert">{error}</p>}

        <button type="submit" className="btn btn--main" disabled={busy}>
          {busy ? "One moment" : START[mode]}
        </button>
        {isMock && <p className="help">Demo mode: the mic is off and no credits are used.</p>}
      </form>
    </main>
  );
}
