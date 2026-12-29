import React, { useState } from "react";
import Avatar from "./Avatar.jsx";

/** What a waiting friend does while someone sings: name the song they think is coming. */
export default function GuessPanel({ room, me, guess, checking, sameRoom, onGuess }) {
  const [text, setText] = useState("");
  const [changing, setChanging] = useState(false);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  const singer = room.current_player_name;
  const mine = room.guessed.includes(me?.id) ? guess : null;
  const others = room.players.filter((p) => p.id !== me?.id && room.guessed.includes(p.id));
  const closed = checking
    ? `Checking ${singer}'s song`
    : room.guesses_locked
    ? "Guesses are closed for this song"
    : sameRoom && room.singing // this phone's owner can hear the singer directly
    ? `Guesses closed when ${singer} began singing`
    : "";

  async function submit(e) {
    e.preventDefault();
    setSending(true);
    setError("");
    try {
      const res = await onGuess(text.trim());
      if (res.ok) setChanging(false);
      else setError(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="guess" aria-label="Guess the song">
      {closed && <h3 role="status">{closed}</h3>}
      {mine && (closed || !changing) ? (
        <p className="guess-mine">
          <span>Your guess: <b>{mine}</b></span>
          {!closed && (
            <button type="button" onClick={() => { setText(mine); setChanging(true); }}>
              Change
            </button>
          )}
        </p>
      ) : !closed && (
        <form onSubmit={submit}>
          <label htmlFor="guess">What will {singer} sing?</label>
          <div>
            <input
              id="guess"
              value={text}
              maxLength={60}
              autoComplete="off"
              enterKeyHint="send"
              placeholder={`A song that starts with ${room.target_sound}`}
              onChange={(e) => setText(e.target.value)}
            />
            <button type="submit" className="btn" disabled={sending || !text.trim()}>Guess</button>
          </div>
          {error ? <p role="alert">{error}</p> : <small>5 points if you&apos;re right, 1 for trying a song we know</small>}
        </form>
      )}
      {others.length > 0 && (
        <p className="guess-others">
          <span aria-hidden="true">{others.map((p) => <Avatar key={p.id} avatar={p.avatar} />)}</span>
          {others.length === 1 ? `${others[0].name} has guessed` : `${others.length} friends have guessed`}
        </p>
      )}
    </section>
  );
}

/** Everyone's guesses. The points stay hidden until the recording has been heard. */
export function GuessList({ guesses, revealed }) {
  const right = guesses.filter((g) => g.right).map((g) => g.name);
  // The server puts the right ones first, which would give the answer away.
  const listed = revealed ? guesses : [...guesses].sort((a, b) => a.name.localeCompare(b.name));
  return (
    <div className="guesses" role={revealed ? "status" : undefined}>
      <h3>{!revealed ? "Who guessed it?" : right.length ? `${right.join(" and ")} guessed it!` : "Nobody guessed it"}</h3>
      <ul>
        {listed.map((g) => (
          <li key={g.player_id} className={revealed && g.right ? "right" : ""}>
            <Avatar avatar={g.avatar} />
            <span>{g.name}: <b>{g.guess}</b></span>
            {revealed && g.points > 0 && <strong>+{g.points}</strong>}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** The room as it stood before a song was accepted, so its title and the guess points don't show early. */
export function beforeReveal(room, guesses) {
  const songs = room.played_songs.slice(0, -1);
  const earned = Object.fromEntries(guesses.map((g) => [g.player_id, g.points]));
  return {
    ...room,
    played_songs: songs,
    total_songs: room.total_songs - 1,
    players: room.players.map((p) => ({ ...p, score: p.score - (earned[p.id] ?? 0) })),
  };
}
