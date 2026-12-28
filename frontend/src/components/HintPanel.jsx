import React, { useEffect, useRef, useState } from "react";
import { getHint } from "../lib/api.js";
import { playInOrder, stopAudio } from "../lib/audio.js";

const STEPS = { cover: "Get a hint", clip: "Hear the song", title: "Show the title" };

/** One song, remembered in steps: its cover, a clip of it, and at last its title. */
export default function HintPanel({ room, disabled, onListening }) {
  const [hint, setHint] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [playing, setPlaying] = useState(false);
  const turn = `${room.code} ${room.round_number} ${room.target_sound}`;
  const turnRef = useRef(turn);
  turnRef.current = turn;

  // A hint belongs to one turn. One already paid for comes back after a refresh.
  useEffect(() => {
    setHint(null);
    setError("");
    if (room.hints_used > 0) ask("show");
    return () => onListening(false);
  }, [turn]);

  async function ask(action) {
    setLoading(true);
    setError("");
    if (action === "another") stopAudio();
    try {
      const res = await getHint(room.code, action);
      if (turnRef.current !== turn) return;
      if (!res.ok) {
        setError(res.message);
        return;
      }
      setHint(res);
      if (res.play) listen(res.clip, true);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  /** The clock waits for the first listen only, so it stays in sight when a clip is repeated. */
  async function listen(clip, first = false) {
    let started = false;
    setError("");
    onListening(first);
    await playInOrder([
      {
        src: clip.url,
        seconds: clip.seconds,
        onStart: () => {
          started = true;
          setPlaying(true);
        },
      },
      { step: () => !started && setError("The clip didn't load. Tap Play to try again.") },
    ]);
    setPlaying(false);
    onListening(false);
  }

  const next = hint ? hint.next : "cover";
  const step = STEPS[next];
  return (
    <>
      <button type="button" className="side-btn side-btn--hint" onClick={() => ask("next")} disabled={disabled || loading || !step}>
        {step ?? "No hints left"}
        {step && <small>2 points</small>}
      </button>
      {hint && (
        <div className="hint-card" aria-live="polite">
          {hint.artwork ? (
            <img className="hint-cover" src={hint.artwork} alt="Album cover" />
          ) : (
            <div className="hint-cover" aria-hidden="true">{hint.blanks[0]}</div>
          )}
          <div className="hint-body">
            {hint.title ? (
              <strong className="hint-title">
                {hint.link ? (
                  <a href={hint.link} target="_blank" rel="noreferrer" title="Full song on Apple Music">{hint.title}</a>
                ) : hint.title}
              </strong>
            ) : (
              <strong className="hint-title blanks" role="img" aria-label={`Title: ${hint.blanks.split(" ").length} words, starting with ${hint.blanks[0]}`}>
                {hint.blanks}
              </strong>
            )}
            <p>
              {hint.language_label}, {hint.source ?? "named after its film or album"}
              {hint.year ? ` (${hint.year})` : ""}
            </p>
            {hint.clip && (
              <div className="act-progress">
                {playing && <div style={{ animationDuration: `${hint.clip.seconds}s` }} />}
              </div>
            )}
            <div className="hint-actions">
              {hint.clip && (
                <button type="button" className="hint-play" onClick={() => (playing ? stopAudio() : listen(hint.clip))} disabled={disabled || loading}>
                  {playing ? "Stop" : "Play"}
                </button>
              )}
              {hint.can_swap && (
                <button type="button" className="hint-swap" onClick={() => ask("another")} disabled={disabled || loading}>
                  Change song
                </button>
              )}
            </div>
            {error && <p role="alert">{error}</p>}
          </div>
        </div>
      )}
      {!hint && error && <p className="hint-error" role="alert">{error}</p>}
    </>
  );
}
